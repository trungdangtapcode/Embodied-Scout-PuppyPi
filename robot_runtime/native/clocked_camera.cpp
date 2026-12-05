// Project transport instrumentation around original gazebo_ros_camera.
// Gazebo and the original plugin render/copy/publish pixels without alteration.
#include <gazebo_plugins/gazebo_ros_camera.h>
#include <gazebo/sensors/Sensor.hh>
#include <ros/ros.h>
#include <std_msgs/String.h>
#include <cstdint>
#include <memory>
#include <sstream>
#include <stdexcept>

namespace puppypi {
class ClockedCamera : public gazebo::GazeboRosCamera {
 public:
  void Load(gazebo::sensors::SensorPtr parent, sdf::ElementPtr sdf) override {
    if (!sdf->HasElement("metadataTopic"))
      throw std::runtime_error("Camera capture metadata topic is required");
    source_ = parent;
    node_.reset(new ros::NodeHandle());
    clock_pub_ = node_->advertise<std_msgs::String>(sdf->Get<std::string>("metadataTopic"), 2);
    gazebo::GazeboRosCamera::Load(parent, sdf);
  }

 protected:
  void OnNewFrame(const unsigned char *image, unsigned int width,
                  unsigned int height, unsigned int depth,
                  const std::string &format) override {
    const auto wall = ros::WallTime::now();
    const auto simulation = source_->LastMeasurementTime();
    const auto capture_sequence = ++capture_sequence_;
    gazebo::GazeboRosCamera::OnNewFrame(image, width, height, depth, format);
    std::ostringstream json;
    json << "{\"schema_version\":1,\"sim_stamp_ns\":"
         << static_cast<uint64_t>(simulation.sec) * 1000000000ULL + simulation.nsec
         << ",\"capture_unix_ns\":" << wall.toNSec()
         << ",\"capture_sequence\":" << capture_sequence
         << ",\"clock_basis\":\"gazebo_render_callback_wall_clock\"}";
    std_msgs::String message;
    message.data = json.str();
    clock_pub_.publish(message);
  }

 private:
  std::uint64_t capture_sequence_ = 0;
  gazebo::sensors::SensorPtr source_;
  std::unique_ptr<ros::NodeHandle> node_;
  ros::Publisher clock_pub_;
};
GZ_REGISTER_SENSOR_PLUGIN(ClockedCamera)
}
