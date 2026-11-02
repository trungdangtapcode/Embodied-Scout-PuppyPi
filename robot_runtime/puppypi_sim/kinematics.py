"""Thin ctypes adapter to original KDL; required solver failures are terminal."""

import ctypes
import math
import xml.etree.ElementTree as ET


class KinematicsError(RuntimeError):
    pass


class KdlLeg:
    method = "original_orocos_kdl_weighted_lma_position_ik_v1"

    def __init__(self, library_path, urdf, root, tip, tolerance, iterations, limits):
        if tolerance <= 0 or iterations < 1 or len(limits) != 2:
            raise KinematicsError("Invalid solver configuration")
        self.native = ctypes.CDLL(str(library_path))
        double_pointer = ctypes.POINTER(ctypes.c_double)
        self.native.pp_kdl_create.argtypes = [
            ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p,
            ctypes.c_double, ctypes.c_int,
        ]
        self.native.pp_kdl_create.restype = ctypes.c_void_p
        self.native.pp_kdl_destroy.argtypes = [ctypes.c_void_p]
        self.native.pp_kdl_fk.argtypes = [ctypes.c_void_p, double_pointer, double_pointer, ctypes.c_int]
        self.native.pp_kdl_axis.argtypes = [ctypes.c_void_p, double_pointer]
        self.native.pp_kdl_ik.argtypes = [
            ctypes.c_void_p, double_pointer, double_pointer, double_pointer, double_pointer,
        ]
        self.native.pp_kdl_error.restype = ctypes.c_char_p
        self.handle = self.native.pp_kdl_create(
            urdf.encode(), root.encode(), tip.encode(), tolerance, iterations,
        )
        if not self.handle:
            raise KinematicsError(self.native.pp_kdl_error().decode())
        self.tolerance = tolerance
        self.limits = limits

    @staticmethod
    def array(values, length):
        values = list(values)
        if len(values) != length or not all(math.isfinite(v) for v in values):
            raise KinematicsError("Invalid finite vector size")
        return (ctypes.c_double * length)(*values)

    def forward(self, values, hip_only=False):
        if not self.handle:
            raise KinematicsError("The native solver is closed")
        output = (ctypes.c_double * 3)()
        code = self.native.pp_kdl_fk(self.handle, self.array(values, 2), output, hip_only)
        if code < 0:
            raise KinematicsError(self.native.pp_kdl_error().decode())
        return tuple(output)

    def solve(self, seed, target):
        if not self.handle:
            raise KinematicsError("The native solver is closed")
        output = (ctypes.c_double * 2)()
        residual = ctypes.c_double()
        code = self.native.pp_kdl_ik(
            self.handle, self.array(seed, 2), self.array(target, 3), output,
            ctypes.byref(residual),
        )
        if code < 0:
            raise KinematicsError("KDL IK status {}: {}".format(
                code, self.native.pp_kdl_error().decode()))
        if not math.isfinite(residual.value) or residual.value > self.tolerance:
            raise KinematicsError("KDL FK residual exceeds the declared tolerance")
        answer = tuple(output)
        if not all(low <= q <= high for q, (low, high) in zip(answer, self.limits)):
            raise KinematicsError("Native IK solution violates a URDF joint limit")
        return answer

    def axis(self):
        if not self.handle:
            raise KinematicsError("The native solver is closed")
        output = (ctypes.c_double * 3)()
        if self.native.pp_kdl_axis(self.handle, output) < 0:
            raise KinematicsError(self.native.pp_kdl_error().decode())
        return tuple(output)

    def close(self):
        if self.handle:
            self.native.pp_kdl_destroy(self.handle)
            self.handle = None


def urdf_leg_solvers(library_path, urdf, config):
    """Use actual URDF limits; unsupported/missing chains are explicit failures."""
    model = ET.fromstring(urdf)
    joints = {j.attrib["name"]: j for j in model.findall("joint")}
    solvers = {}
    try:
        for leg in ("lf", "rf", "lb", "rb"):
            bounds = []
            for number in (1, 2):
                limit = joints[leg + "_joint" + str(number)].find("limit")
                bounds.append((float(limit.attrib["lower"]), float(limit.attrib["upper"])))
            solvers[leg] = KdlLeg(
                library_path, urdf, "base_link", leg + "_link3",
                config["ik_tolerance_m"], config["ik_iterations"], bounds,
            )
        return solvers
    except Exception:
        for solver in solvers.values():
            solver.close()
        raise
