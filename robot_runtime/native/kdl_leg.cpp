// Project-owned C ABI adapter. IK/FK execute the installed original Orocos KDL.
// No independently implemented IK or alternate solver is provided here.
#include <kdl/chainfksolverpos_recursive.hpp>
#include <kdl/chainiksolverpos_lma.hpp>
#include <kdl/tree.hpp>
#include <kdl_parser/kdl_parser.hpp>
#include <cmath>
#include <memory>
#include <stdexcept>
#include <string>

namespace {
thread_local std::string last_error;
struct Leg {
  KDL::Chain chain;
  std::unique_ptr<KDL::ChainFkSolverPos_recursive> fk;
  std::unique_ptr<KDL::ChainIkSolverPos_LMA> ik;
  unsigned hip_segment = 0;
  Leg(const char *urdf, const char *root, const char *tip, double eps, int iterations) {
    KDL::Tree tree;
    if (!kdl_parser::treeFromString(urdf, tree) || !tree.getChain(root, tip, chain))
      throw std::runtime_error("KDL could not parse the requested URDF chain");
    if (chain.getNrOfJoints() != 2)
      throw std::runtime_error("The planar leg adapter requires exactly two joints");
    for (unsigned i = 0; i < chain.getNrOfSegments(); ++i) {
      if (chain.getSegment(i).getJoint().getType() != KDL::Joint::None) {
        hip_segment = i + 1;
        break;
      }
    }
    fk.reset(new KDL::ChainFkSolverPos_recursive(chain));
    Eigen::Matrix<double, 6, 1> weights;
    weights << 1, 1, 1, 0, 0, 0;
    ik.reset(new KDL::ChainIkSolverPos_LMA(chain, weights, eps, iterations));
  }
};
KDL::JntArray joints(const double *values) {
  KDL::JntArray q(2);
  for (int i = 0; i < 2; ++i) {
    if (!std::isfinite(values[i])) throw std::runtime_error("Nonfinite joint input");
    q(i) = values[i];
  }
  return q;
}
}

extern "C" {
const char *pp_kdl_error() { return last_error.c_str(); }
void *pp_kdl_create(const char *urdf, const char *root, const char *tip,
                    double eps, int iterations) {
  try { return new Leg(urdf, root, tip, eps, iterations); }
  catch (const std::exception &e) { last_error = e.what(); return nullptr; }
}
void pp_kdl_destroy(void *handle) { delete static_cast<Leg *>(handle); }
int pp_kdl_fk(void *handle, const double *values, double *xyz, int hip_only) {
  try {
    auto &leg = *static_cast<Leg *>(handle);
    KDL::Frame frame;
    int code = leg.fk->JntToCart(joints(values), frame,
                               hip_only ? static_cast<int>(leg.hip_segment) : -1);
    if (code < 0) { last_error = leg.fk->strError(code); return code; }
    for (int i = 0; i < 3; ++i) xyz[i] = frame.p(i);
    return 0;
  } catch (const std::exception &e) { last_error = e.what(); return -1000; }
}
int pp_kdl_axis(void *handle, double *axis) {
  try {
    auto &leg = *static_cast<Leg *>(handle);
    KDL::JntArray zero(2);
    zero.data.setZero();
    KDL::Frame parent;
    int code = leg.fk->JntToCart(zero, parent, leg.hip_segment - 1);
    if (code < 0) return code;
    KDL::Vector normal = parent.M * leg.chain.getSegment(leg.hip_segment - 1).getJoint().JointAxis();
    for (int i = 0; i < 3; ++i) axis[i] = normal(i);
    return 0;
  } catch (const std::exception &e) { last_error = e.what(); return -1000; }
}
int pp_kdl_ik(void *handle, const double *seed, const double *xyz,
              double *output, double *residual) {
  try {
    auto &leg = *static_cast<Leg *>(handle);
    for (int i = 0; i < 3; ++i)
      if (!std::isfinite(xyz[i])) throw std::runtime_error("Nonfinite target input");
    KDL::JntArray answer(2);
    int code = leg.ik->CartToJnt(joints(seed), KDL::Frame(KDL::Vector(xyz[0], xyz[1], xyz[2])), answer);
    KDL::Frame reached;
    if (leg.fk->JntToCart(answer, reached) < 0)
      throw std::runtime_error("Native FK validation failed");
    *residual = (reached.p - KDL::Vector(xyz[0], xyz[1], xyz[2])).Norm();
    for (int i = 0; i < 2; ++i) output[i] = answer(i);
    if (code < 0) last_error = leg.ik->strError(code);
    return code;
  } catch (const std::exception &e) { last_error = e.what(); return -1000; }
}
}
