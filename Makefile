.DEFAULT_GOAL := sim
.PHONY: web sim learn studio build test smoke setup train reachability
reachability:
	.venv-motion/bin/python -m tools.reachability
train:
	.venv/bin/python -c 'from robowire.train import train; train()'
web sim learn:
	.venv/bin/python tools/launch.py $@
studio:
	DISABLE_TELEMETRY=1 .tools/blender --factory-startup assets/RoboWire.blend --python tools/blender_mcp.py
build:
	.tools/blender -b -t 10 --python-exit-code 1 --python tools/build.py
	.venv/bin/python -m tools.physics
	.venv/bin/python -m tools.splats
test:
	.venv/bin/python -m unittest discover -s tests
smoke:
	LD_PRELOAD=libgomp.so.1 GLIBC_TUNABLES=glibc.rtld.optional_static_tls=16384 .venv-isaac/bin/python -u tools/isaac.py
setup:
	bash tools/setup.sh
