"""Build an isolated URDF articulation and freely moving service parts in Kit."""

import math

import numpy as np
from pxr import Gf, PhysxSchema, UsdGeom, UsdPhysics, UsdShade
from scipy.spatial.transform import Rotation

from robowire.motion import JOINTS, MASS, forward
from robowire.station import BASE_Z, BUTTON, FACE, HANDLE, HEIGHT, SLOT, SPACING


def quat(r):
    x,y,z,w = Rotation.from_matrix(r).as_quat()
    return Gf.Quatf(float(w),float(x),float(y),float(z))


def body(stage, name, p, mass, r=np.eye(3), gravity=True):
    obj = UsdGeom.Xform.Define(stage,name)
    obj.AddTranslateOp().Set(Gf.Vec3d(*map(float,p)))
    obj.AddOrientOp().Set(quat(r))
    prim = obj.GetPrim()
    UsdPhysics.RigidBodyAPI.Apply(prim)
    m = UsdPhysics.MassAPI.Apply(prim)
    m.CreateMassAttr(mass)
    if not gravity:
        PhysxSchema.PhysxRigidBodyAPI.Apply(prim).CreateDisableGravityAttr(True)
        m.CreateDiagonalInertiaAttr(Gf.Vec3f(max(.00001,mass*.004)))
        m.CreateCenterOfMassAttr(Gf.Vec3f(0))
    return prim


def collider(stage, path, pos, size, mat=None):
    cube = UsdGeom.Cube.Define(stage,path)
    cube.CreateSizeAttr(1)
    cube.AddTranslateOp().Set(Gf.Vec3d(*map(float,pos)))
    cube.AddScaleOp().Set(Gf.Vec3d(*map(float,size)))
    prim = cube.GetPrim()
    UsdPhysics.CollisionAPI.Apply(prim)
    api = PhysxSchema.PhysxCollisionAPI.Apply(prim)
    api.CreateContactOffsetAttr(.0006)
    api.CreateRestOffsetAttr(0)
    if mat:
        UsdShade.MaterialBindingAPI.Apply(prim).Bind(mat, materialPurpose="physics")
    return prim


def material(stage, path, mu):
    mat = UsdShade.Material.Define(stage,path)
    props = UsdPhysics.MaterialAPI.Apply(mat.GetPrim())
    props.CreateStaticFrictionAttr(mu)
    props.CreateDynamicFrictionAttr(mu)
    PhysxSchema.PhysxMaterialAPI.Apply(mat.GetPrim()).CreateFrictionCombineModeAttr("max")
    return mat


def joint(stage, path, parent, child, offset, r, axis=None, linear=False):
    cls = UsdPhysics.FixedJoint if axis is None else (
        UsdPhysics.PrismaticJoint if linear else UsdPhysics.RevoluteJoint)
    j = cls.Define(stage,path)
    if parent:
        j.CreateBody0Rel().SetTargets([parent])
    j.CreateBody1Rel().SetTargets([child])
    j.CreateLocalPos0Attr(Gf.Vec3f(*map(float,offset)))
    j.CreateLocalPos1Attr(Gf.Vec3f(0))
    alignment = np.eye(3)
    if axis is not None:
        j.CreateAxisAttr("X")
        alignment = Rotation.align_vectors([axis],[[1,0,0]])[0].as_matrix()
    j.CreateLocalRot0Attr(quat(r@alignment))
    j.CreateLocalRot1Attr(quat(alignment))
    return j


class Rig:
    def __init__(self,stage,env,initial,offset=0,mobile=False):
        self.env = env
        self.drives, self.links = {}, {}
        self.base = np.array([0.,offset,0.])
        root = env+"/R1"
        prim = UsdGeom.Xform.Define(stage,root).GetPrim()
        UsdPhysics.ArticulationRootAPI.Apply(prim)
        props = PhysxSchema.PhysxArticulationAPI.Apply(prim)
        props.CreateSolverPositionIterationCountAttr(32)
        props.CreateSolverVelocityIterationCountAttr(8)
        props.CreateEnabledSelfCollisionsAttr(False)
        pad = material(stage,env+"/Rubber",2.0)
        for link,(p,r) in forward(initial).items():
            path = root+"/"+link
            b = body(stage,path,p+self.base,MASS[link],r,mobile)
            self.links[link] = b
            if mobile and link.startswith("wheel_motor_link"):
                tyre = UsdGeom.Cylinder.Define(stage,path+"/Tyre")
                tyre.CreateAxisAttr("Y")
                tyre.CreateRadiusAttr(.07)
                tyre.CreateHeightAttr(.07)
                UsdPhysics.CollisionAPI.Apply(tyre.GetPrim())
                UsdShade.MaterialBindingAPI.Apply(tyre.GetPrim()).Bind(pad,materialPurpose="physics")
            elif mobile and link=="base_link":
                collider(stage,path+"/Base",(0,0,.17),(.56,.55,.21))
            elif "finger_link" in link:
                side = 1 if ("left" in link)==link.endswith("1") else -1
                collider(stage,path+"/Pad",(.035,-side*.00845,0),(.024,.010,.018),pad)
                PhysxSchema.PhysxContactReportAPI.Apply(b).CreateThresholdAttr(0)
            elif "gripper_link" in link:
                collider(stage,path+"/Palm",(-.034,0,0),(.065,.093,.055))
            elif link.endswith("arm_link2"):
                collider(stage,path+"/Upper",(-.17,0,0),(.31,.05,.05))
            elif link.endswith("arm_link4"):
                collider(stage,path+"/Fore",(.12,0,0),(.21,.05,.05))
        if not mobile:
            joint(stage,root+"/Brake",None,root+"/base_link",self.base+[0,0,BASE_Z],np.eye(3))
        for name,j in JOINTS.items():
            fixed,linear = j["kind"]=="fixed", j["kind"]=="prismatic"
            dof = joint(stage,root+"/"+name,root+"/"+j["parent"],root+"/"+j["child"],
                        j["offset"],j["rotation"],None if fixed else j["axis"],linear)
            if fixed:
                continue
            factor = 1 if linear else 180/math.pi
            if j["limits"]:
                low,high,effort,speed = j["limits"]
                dof.CreateLowerLimitAttr(low*factor)
                dof.CreateUpperLimitAttr(high*factor)
                PhysxSchema.PhysxJointAPI.Apply(dof.GetPrim()).CreateMaxJointVelocityAttr(speed*factor)
            drive = UsdPhysics.DriveAPI.Apply(dof.GetPrim(),"linear" if linear else "angular")
            if mobile and name.startswith("wheel_motor"):
                drive.CreateTypeAttr("force")
                drive.CreateStiffnessAttr(0)
                drive.CreateDampingAttr(.27)
                drive.CreateMaxForceAttr(12)
                self.drives[name] = (drive.CreateTargetVelocityAttr(0),factor)
                continue
            drive.CreateTypeAttr("force" if linear else "acceleration")
            drive.CreateStiffnessAttr(4500 if linear else 32000/factor)
            drive.CreateDampingAttr(22 if linear else 355/factor)
            drive.CreateMaxForceAttr(28 if linear else (j["limits"][2] if j["limits"] else 45))
            self.drives[name] = (drive.CreateTargetPositionAttr(initial.get(name,0)*factor),factor)

    def set(self,targets):
        for name,v in targets.items():
            attr,k = self.drives[name]
            attr.Set(float(v*k))


def fixture(stage,rig,shift,task,width):
    env = rig.env
    objects = {}
    y = SLOT+shift
    def block(name,xyz,dims):
        return collider(stage,env+"/"+name,rig.base+xyz,dims)

    def part(name,xyz,mass):
        objects[name] = body(stage,env+"/"+name,rig.base+xyz,mass)
        return env+"/"+name

    block("Floor",[0,0,-.05],(3,2.4,.1))
    if task=="drive":
        return objects
    if task=="psu":
        block("Stop",[.997,SLOT,HEIGHT],(.026,.214,.083))
        # PSU control cases vary mass by +/- 0.2 kg (shift = +/- 2 mm on other fixtures).
        name = part("PSU_B",[HANDLE,SLOT,HEIGHT],1.3+shift*100)
        collider(stage,name+"/Housing",(.206,0,0),(.32,.19,.072))
        collider(stage,name+"/Grip",(.016,0,0),(.06,.04,.027))
        rail = joint(stage,env+"/Slide",None,name,rig.base+[HANDLE,SLOT,HEIGHT],
                     np.eye(3),[1,0,0],True)
        rail.CreateLowerLimitAttr(-.162)
        rail.CreateUpperLimitAttr(.002)
        return objects
    if task == "cube":
        block("Table",[.58,y,HEIGHT-.05],(.32,.48,.05))
        cube = part("Cube",[HANDLE,y,HEIGHT+.001],.055)
        collider(stage,cube+"/Block",(0,0,0),(.048,.048,.05))
        return objects
    block("Backplane",[.805,y,HEIGHT],(.04,.46,.6))
    for slot,z in enumerate([HEIGHT,HEIGHT+SPACING,HEIGHT-SPACING]):
        block(f"Shelf{slot}",[.709,y,z-.019],(.142,.112,.01))
        for side in (-1,1):
            block(f"Guide{slot}_{side+1}",[.717,y+side*.044,z],(.132,.006,.031))
        if slot == 2:
            continue
        name = part(("SSD_A","SSD_B")[slot],[HANDLE,y,z+.0005],.064)
        collider(stage,name+"/Case",(.084,0,0),(.106,.069,.028))
        collider(stage,name+"/Handle",(.01,0,0),(.052,width,.022))
        PhysxSchema.PhysxRigidBodyAPI.Apply(objects[name.split("/")[-1]]).CreateSolverPositionIterationCountAttr(32)
    xyz = rig.base+[FACE-.015,BUTTON,HEIGHT]
    button = part("ReleaseButton",[FACE-.015,BUTTON,HEIGHT],.04)
    collider(stage,button+"/Cap",(0,0,0),(.018,.023,.023))
    slide = joint(stage,env+"/Spring",None,button,xyz,np.eye(3),[1,0,0],True)
    slide.CreateLowerLimitAttr(0)
    slide.CreateUpperLimitAttr(.01)
    drive = UsdPhysics.DriveAPI.Apply(slide.GetPrim(),"linear")
    drive.CreateStiffnessAttr(180)
    drive.CreateDampingAttr(5)
    drive.CreateTargetPositionAttr(0)
    block("Catch",[.642,y+.03,HEIGHT],(.006,.009,.02))
    return objects
