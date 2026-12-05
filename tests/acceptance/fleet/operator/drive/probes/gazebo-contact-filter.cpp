#include <gazebo/common/Plugin.hh>
#include <gazebo/physics/physics.hh>
#include <gazebo/transport/transport.hh>

#include <chrono>
#include <iostream>
#include <map>
#include <stdexcept>
#include <string>
#include <unordered_set>

namespace {
class ContactFilter : public gazebo::WorldPlugin {
 public:
  void Load(gazebo::physics::WorldPtr world, sdf::ElementPtr config) override {
    std::map<std::string, gazebo::physics::CollisionPtr> collisions;
    auto entry = config->GetElement("model");
    for (; entry; entry = entry->GetNextElement("model")) {
      const auto name = entry->Get<std::string>();
      const auto model = world->ModelByName(name);
      if (!model || !model->IsStatic())
        throw std::runtime_error("Expected an existing static Gazebo model: " + name);
      std::size_t count = 0;
      for (const auto& link : model->GetLinks()) {
        for (const auto& collision : link->GetCollisions()) {
          collisions.emplace(collision->GetScopedName(), collision);
          ++count;
        }
      }
      if (count == 0)
        throw std::runtime_error("Gazebo model has no collision shapes: " + name);
    }
    if (collisions.empty()) throw std::runtime_error("No Gazebo collisions selected");
    const auto retained = world->Physics()->GetContactManager()->CreateFilter("scout_acceptance_collision_inputs", collisions);
    if (retained.empty()) throw std::runtime_error("Gazebo failed to retain the selected contact feedback");
    world_ = world;
    node_.reset(new gazebo::transport::Node());
    node_->Init(world->Name());
    const std::string topic = "~/scout_acceptance_contacts/contacts";
    publisher_ = node_->Advertise<gazebo::msgs::Contacts>(topic, 1);
    for (const auto& entry : collisions) collisions_.insert(entry.second.get());
    updated_ = gazebo::event::Events::ConnectWorldUpdateEnd([this] { PublishSample(); });
    for (const auto& entry : collisions)
      std::cout << "Acceptance contact filter " << topic << " " << entry.first << std::endl;
  }

 private:
  void PublishSample() {
    using Clock = std::chrono::steady_clock;
    const auto now = Clock::now();
    if (now - previous_ < std::chrono::milliseconds(10)) return;
    previous_ = now;
    if (!publisher_->HasConnections()) return;
    const auto world = world_.lock();
    if (!world) return;

    // Gazebo fires this event after PublishContacts and before the next physics step.
    const auto manager = world->Physics()->GetContactManager();
    gazebo::msgs::Contacts message;
    for (unsigned int i = 0; i < manager->GetContactCount(); ++i) {
      const auto contact = manager->GetContact(i);
      if (contact->count > 0 && (collisions_.count(contact->collision1) || collisions_.count(contact->collision2)))
        contact->FillMsg(*message.add_contact());
    }
    gazebo::msgs::Set(message.mutable_time(), world->SimTime());
    publisher_->Publish(message);
  }

  boost::weak_ptr<gazebo::physics::World> world_;
  gazebo::transport::NodePtr node_;
  gazebo::transport::PublisherPtr publisher_;
  std::unordered_set<gazebo::physics::Collision*> collisions_;
  std::chrono::steady_clock::time_point previous_{};
  gazebo::event::ConnectionPtr updated_;
};

GZ_REGISTER_WORLD_PLUGIN(ContactFilter)
}
