# Serpuga control

ROS 2 Humble (Ubuntu 22.04). First hardware bring-up: Dimension Engineering
Sabertooth 2x32 over native USB, one brushed DC motor on M1A/M1B.
The command is a normalized open-loop output, not measured speed, current or torque.

## Hardware setup

- USB direct mode: DIP 1 ON, 2 OFF, 4 ON, 5 ON. DIP 3 depends on battery
  protection; for Li-ion use OFF with correct cell count/cutoff configured.
  DIP 6 OFF enables hardware inhibit via A1/A2 (A1 must be high to run M1);
  ON disables it. Prefer a physical stop independent of ROS.
- Use the already validated precharge circuit before closing the main switch.
  Never drive the motor through the precharge resistor.
- In DEScribe, keep ASCII commands enabled, addresses M1/M2 at defaults,
  configure a finite Serial Timeout (e.g. 0.5 s), and set motor current
  limit and ramping suitable for the motor, BMS and mechanics.
  Verify hardware timeout by a controlled communication-loss test with the
  motor unloaded and a physical stop available. The ROS node cannot read or
  verify the saved timeout; confirmation parameter is an operator assertion.
- No other application should access the serial port. Verify battery/BMS can
  accept regenerative current. First tests with mechanism secured/unloaded.
- Manual: https://www.dimensionengineering.com/datasheets/Sabertooth2x32.pdf
  (printed pages 24, 29, 42–45).

## Install

```bash
source /opt/ros/humble/setup.bash
mkdir -p ~/serpuga_ws/src
cd ~/serpuga_ws/src
git clone https://github.com/JaimeBravoAlgaba/serpuga-control.git
cd ~/serpuga_ws
rosdep install --from-paths src --ignore-src -r -y
colcon build
source install/setup.bash
```

For Humble, use the regular build above if a newer setuptools rejects the legacy editable install option. If retrying after a failed symlink build, remove the generated build/install/log directories first. Prefer the Ubuntu system Python toolchain.

If serial access is denied: `sudo usermod -aG dialout "$USER"`, then log out
and back in. Locate the device using `ls -l /dev/serial/by-id/` or
`ls /dev/ttyACM*`. Use the persistent path if available.

## Run

After configuring and verifying the controller's hardware timeout:

```bash
ros2 launch serpuga_control sabertooth.launch.py port:=/dev/ttyACM0 hardware_timeout_confirmed:=true
```

By default M1 is disarmed and limited to 20% of full-scale output.
M2 is sent zero at startup and is not otherwise commanded.
In a second terminal (source ROS and workspace first):

```bash
ros2 service call /serpuga/sabertooth/enable std_srvs/srv/SetBool "{data: true}"
ros2 topic pub -r 10 /serpuga/sabertooth/motor1/command std_msgs/msg/Float32 "{data: 0.05}"
```

Start with low commands. Ctrl+C on the publisher triggers the 0.3 s
command watchdog, sending zero and disarming. To reverse, first stop
and wait for the motor to settle, then re-enable and publish -0.05.
If no first command arrives within 10 s of enable, the node disarms.
Explicit stop from another terminal:

```bash
ros2 service call /serpuga/sabertooth/enable std_srvs/srv/SetBool "{data: false}"
```

| Interface | Type | Purpose |
|---|---|---|
| /serpuga/sabertooth/motor1/command | std_msgs/Float32 | Normalized -1..1, clamped to max_output |
| /serpuga/sabertooth/enable | std_srvs/SetBool | Arm/disarm |
| /serpuga/sabertooth/armed | std_msgs/Bool | Software armed state |
| /serpuga/sabertooth/sent_motor1 | std_msgs/Float32 | Last successfully written normalized command (not feedback) |

Parameters in config/sabertooth.yaml; all are startup-only. Launch arguments
port and hardware_timeout_confirmed override YAML values. Node defaults to 20 Hz,
monotonic 0.3 s watchdog, 10 s initial arm window and max_output=0.2.
On invalid command or timeout the node disarms. Serial faults latch until
process restart, which starts disarmed. Shutdown sends zero best effort;
USB write success does not confirm motor action. A physical stop and verified
controller watchdog are essential, especially on host/USB failure.
Do not use DEScribe simultaneously with the node. This is a bench-test driver,
not a safety-rated controller.

## Tests

```bash
cd ~/serpuga_ws
colcon test --packages-select serpuga_control
colcon test-result --verbose
```

Pure Python tests also run with `python3 -m pytest -q` in the repository.
No encoder, measured speed, closed loop or M2 motion control is implemented yet.
License selection pending.
