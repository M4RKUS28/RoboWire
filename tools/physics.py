from pathlib import Path

from pxr import Sdf, Usd, UsdGeom, UsdLux, UsdPhysics

from robowire.layout import PROPS, RACKS

assets = Path(__file__).resolve().parents[1] / "assets"
layer = Sdf.Layer.CreateAnonymous(".usda")
layer.subLayerPaths = ["geometry.usdc"]
layer.Export(str(assets / "RoboWire.usda"))
stage = Usd.Stage.Open(str(assets / "RoboWire.usda"))
UsdGeom.SetStageMetersPerUnit(stage, 1)
UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
stage.SetDefaultPrim(stage.GetPrimAtPath("/World"))
UsdPhysics.Scene.Define(stage, "/World/Physics")
UsdLux.DomeLight.Define(stage, "/World/Sky").CreateIntensityAttr(850)
body = UsdPhysics.RigidBodyAPI.Apply(stage.GetPrimAtPath("/World/R1"))
body.CreateKinematicEnabledAttr(True)
blocks = {name: (x, y, .8, 1.16, 2.25) for name, (x, y) in RACKS.items()}
blocks.update({f"Equipment{i}": prop[1:] for i, prop in enumerate(PROPS)})
blocks["Floor"] = (0, 0, 14.4, 9.6, -.29)
for name, (x, y, w, d, h) in blocks.items():
    cube = UsdGeom.Cube.Define(stage, f"/World/Colliders/{name}")
    cube.CreateSizeAttr(1)
    cube.AddTranslateOp().Set((x, y, h / 2))
    cube.AddScaleOp().Set((w, d, abs(h)))
    cube.CreateVisibilityAttr("invisible")
    UsdPhysics.CollisionAPI.Apply(cube.GetPrim())
base = UsdGeom.Cylinder.Define(stage, "/World/R1/Footprint")
base.CreateRadiusAttr(.48)
base.CreateHeightAttr(1.7)
base.AddTranslateOp().Set((0, 0, .86))
base.CreateVisibilityAttr("invisible")
UsdPhysics.CollisionAPI.Apply(base.GetPrim())
stage.GetRootLayer().Save()
