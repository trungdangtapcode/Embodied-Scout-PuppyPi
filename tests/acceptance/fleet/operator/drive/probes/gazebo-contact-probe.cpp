#include <gazebo/gazebo_client.hh>
#include <gazebo/msgs/msgs.hh>
#include <gazebo/transport/transport.hh>

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <mutex>
#include <poll.h>
#include <sstream>
#include <string>
#include <unordered_set>
#include <utility>
#include <unistd.h>

using WallClock = std::chrono::system_clock;
using SteadyClock = std::chrono::steady_clock;

void observeWorldClock(ConstWorldStatisticsPtr& message) {
  const auto received = WallClock::now();
  const auto receipt = std::chrono::duration_cast<std::chrono::nanoseconds>(received.time_since_epoch()).count();
  const auto simStamp = static_cast<long long>(message->sim_time().sec()) * 1000000000LL + message->sim_time().nsec();
  const auto worldReal = static_cast<long long>(message->real_time().sec()) * 1000000000LL + message->real_time().nsec();
  std::ostringstream line;
  line << "{\"sim_stamp_ns\":" << simStamp << ",\"world_real_ns\":" << worldReal
       << ",\"received_unix_ns\":" << receipt << ",\"iterations\":" << message->iterations()
       << ",\"paused\":" << std::boolalpha << message->paused() << "}";
  std::cout << line.str() << std::endl;
}

class WorldPoseProbe {
 public:
  explicit WorldPoseProbe(const std::string& model) : model_(model) {}

  void observe(ConstPosesStampedPtr& message) {
    const auto received = WallClock::now();
    for (const auto& pose : message->pose()) {
      if (pose.name() != model_) continue;
      const auto& position = pose.position();
      if (!std::isfinite(position.x()) || !std::isfinite(position.y()) ||
          !std::isfinite(position.z())) return;
      const auto stamp = static_cast<long long>(message->time().sec()) * 1000000000LL + message->time().nsec();
      const auto receipt = std::chrono::duration_cast<std::chrono::nanoseconds>(received.time_since_epoch()).count();
      std::ostringstream line;
      line << std::setprecision(14) << "{\"sim_stamp_ns\":" << stamp
           << ",\"received_unix_ns\":" << receipt << ",\"model\":" << std::quoted(model_)
           << ",\"model_id\":" << pose.id() << ",\"pose\":{\"x_m\":" << position.x()
           << ",\"y_m\":" << position.y() << ",\"z_m\":" << position.z() << "}}";
      std::cout << line.str() << std::endl;
      return;
    }
  }

 private:
  const std::string model_;
};

class ContactProbe {
 public:
  ContactProbe(const std::string& model, std::unordered_set<std::string> obstacles, bool sample_receipts)
      : prefix_(model + "::"), obstacles_(std::move(obstacles)), sample_receipts_(sample_receipts) {}

  void observe(ConstContactsPtr& message) {
    const auto received = WallClock::now();
    const auto now = SteadyClock::now();
    const std::lock_guard<std::mutex> guard(lock_);
    if (sample_receipts_ && now - previous_ < std::chrono::milliseconds(10)) return;
    previous_ = now;

    const auto stamp = static_cast<long long>(message->time().sec()) * 1000000000LL + message->time().nsec();
    const auto receipt = std::chrono::duration_cast<std::chrono::nanoseconds>(received.time_since_epoch()).count();
    std::ostringstream line;
    line << std::setprecision(12) << "{\"sim_stamp_ns\":" << stamp
         << ",\"received_unix_ns\":" << receipt << ",\"pairs\":[";
    bool first = true;
    for (const auto& contact : message->contact()) {
      const auto& a = contact.collision1();
      const auto& b = contact.collision2();
      const bool robot1 = a.compare(0, prefix_.size(), prefix_) == 0;
      if (!robot1 && b.compare(0, prefix_.size(), prefix_) != 0) continue;
      const auto& other = robot1 ? b : a;
      if (!obstacles_.empty() && obstacles_.count(other.substr(0, other.find("::"))) == 0) continue;
      if (!first) line << ',';
      first = false;
      line << "{\"robot_collision\":" << std::quoted(robot1 ? a : b)
           << ",\"other_collision\":" << std::quoted(other)
           << ",\"points_world_m\":[";
      for (int index = 0; index < contact.position_size(); ++index) {
        if (index != 0) line << ',';
        const auto& position = contact.position(index);
        vector(line, {position.x(), position.y(), position.z()});
      }
      std::array<double, 3> force{};
      for (const auto& wrench : contact.wrench()) {
        const auto& sample = robot1 ? wrench.body_1_wrench().force() : wrench.body_2_wrench().force();
        force[0] += sample.x();
        force[1] += sample.y();
        force[2] += sample.z();
      }
      line << "],\"wrench_count\":" << contact.wrench_size() << ",\"robot_force_link_n\":";
      if (contact.wrench_size() > 0) vector(line, force);
      else line << "null";
      line << '}';
    }
    if (first && !obstacles_.empty()) return;
    std::cout << line.str() << "]}" << std::endl;
  }

 private:
  static void vector(std::ostream& out, const std::array<double, 3>& xyz) {
    if (std::isfinite(xyz[0]) && std::isfinite(xyz[1]) && std::isfinite(xyz[2])) {
      out << '[' << xyz[0] << ',' << xyz[1] << ',' << xyz[2] << ']';
    } else {
      out << "null";
    }
  }

  const std::string prefix_;
  const std::unordered_set<std::string> obstacles_;
  const bool sample_receipts_;
  SteadyClock::time_point previous_{};
  std::mutex lock_;
};

int main(int argc, char** argv) {
  const bool pose_only = argc == 3 && std::string(argv[2]) == "--world-pose";
  const bool clock_only = argc == 3 && std::string(argv[2]) == "--world-clock";
  const bool scoped_contacts = argc >= 3 && std::string(argv[2]) == "--scoped-contacts";
  const bool global_contacts = argc >= 4 && std::string(argv[2]) == "--global-contacts";
  if (argc != 2 && !pose_only && !clock_only && !scoped_contacts && !global_contacts) return 2;
  if (!gazebo::client::setup()) return 3;
  const auto first_obstacle = argv + std::min(argc, 3);
  ContactProbe contacts(argv[1], std::unordered_set<std::string>(first_obstacle, argv + argc), argc == 2);
  WorldPoseProbe world_pose(argv[1]);
  gazebo::transport::NodePtr node(new gazebo::transport::Node());
  node->Init();
  gazebo::transport::SubscriberPtr subscription;
  if (clock_only)
    subscription = node->Subscribe("~/world_stats", observeWorldClock);
  else if (pose_only)
    subscription = node->Subscribe("~/pose/info", &WorldPoseProbe::observe, &world_pose);
  else
    subscription = node->Subscribe(scoped_contacts ? "~/scout_acceptance_contacts/contacts" : "~/physics/contacts",
                                   &ContactProbe::observe, &contacts);
  pollfd input{STDIN_FILENO, POLLIN, 0};
  // An EOF from the owning test stops the observer. The timeout bounds an orphaned observer.
  poll(&input, 1, 40000);
  subscription.reset();
  node->Fini();
  gazebo::client::shutdown();
}
