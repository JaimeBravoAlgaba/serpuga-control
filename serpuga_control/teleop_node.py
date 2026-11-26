"""PS4 teleoperation for Serpuga; no direct hardware access."""
import math
import time

import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import QoSProfile, qos_profile_sensor_data
from rcl_interfaces.msg import ParameterDescriptor
from sensor_msgs.msg import Joy
from std_msgs.msg import Bool, Float32
from std_srvs.srv import SetBool

from .teleop import RisingEdge, decode


class TeleopNode(Node):
    def __init__(self):
        super().__init__('teleop')

        def param(name, default):
            return self.declare_parameter(
                name, default, ParameterDescriptor(read_only=True)).value

        self.motor_axis = param('motor1_axis', 1)
        self.trigger_axis = param('enable_trigger_axis', 4)
        self.button = param('enable_button', 0)
        self.threshold = param('trigger_threshold', 0.8)
        self.trigger_sign = param('trigger_sign', -1.0)
        self.deadzone = param('deadzone', 0.05)
        self.invert = param('invert_motor1', False)
        self.max_output = param('max_output', 1.0)
        self.rate = param('publish_rate_hz', 20.0)
        self.joy_timeout = param('joystick_timeout_s', 0.2)
        self.state_timeout = param('armed_timeout_s', 0.3)
        if (min(self.motor_axis, self.trigger_axis, self.button) < 0
                or self.trigger_sign not in (-1.0, 1.0)
                or not 0 < self.threshold <= 1
                or not 0 <= self.deadzone < 1
                or not 0 < self.max_output <= 1
                or not 5 <= self.rate <= 100
                or not all(math.isfinite(t) and t >= 2 / self.rate
                           for t in (self.joy_timeout, self.state_timeout))):
            raise ValueError('invalid teleoperation parameters')

        self.edge = RisingEdge()
        self.last_joy = None
        self.last_state = None
        self.armed = False
        self.active = False
        self.pending = None
        self.pending_target = False
        self.stop_requested = False
        self.command = 0.0
        self.last_retry = 0.0
        qos = QoSProfile(depth=1)
        self.pub = self.create_publisher(Float32, '/serpuga/sabertooth/motor1/command', qos)
        self.create_subscription(Joy, '/joy', self.on_joy, qos_profile_sensor_data)
        self.create_subscription(Bool, '/serpuga/sabertooth/armed', self.on_armed, qos)
        self.client = self.create_client(SetBool, '/serpuga/sabertooth/enable')
        self.clock_steady = Clock(clock_type=ClockType.STEADY_TIME)
        self.create_timer(1.0 / self.rate, self.tick, clock=self.clock_steady)
        self.get_logger().info('PS4 teleop ready: L2 + Cross toggles M1; left stick Y commands output.')

    def fresh(self, timestamp, timeout):
        return timestamp is not None and time.monotonic() - timestamp < timeout

    def on_armed(self, msg):
        self.last_state = time.monotonic()
        was_armed = self.armed
        self.armed = msg.data
        if was_armed and not self.armed and self.active:
            self.active = False
            self.edge.reset()

    def request(self, enable):
        if self.pending is not None or not self.client.service_is_ready():
            return False
        req = SetBool.Request(data=enable)
        try:
            self.pending = self.client.call_async(req)
        except Exception as exc:
            self.get_logger().error(f'Enable service request failed: {exc}')
            return False
        self.pending_target = enable
        self.pending.add_done_callback(self.on_response)
        return True

    def on_response(self, future):
        target = self.pending_target
        self.pending = None
        try:
            result = future.result()
            success = result.success
            self.get_logger().info(result.message)
        except Exception as exc:
            self.get_logger().error(f'Enable service error: {exc}')
            success = False
        if target:
            if (success and not self.stop_requested
                    and self.fresh(self.last_joy, self.joy_timeout)
                    and self.fresh(self.last_state, self.state_timeout)):
                self.active = True
            else:
                self.stop_requested = True
        elif success:
            self.stop_requested = False

    def stop(self):
        owned = self.active or (self.pending is not None and self.pending_target)
        already_stopping = self.stop_requested
        self.active = False
        self.command = 0.0
        if owned and not already_stopping:
            self.pub.publish(Float32(data=0.0))
            self.stop_requested = True

    def on_joy(self, msg):
        # Check gaps even if a new message arrives before the next timer tick.
        if not self.fresh(self.last_joy, self.joy_timeout):
            self.stop()
            self.edge.reset()
        try:
            command, pressed = decode(
                msg.axes, msg.buttons, self.motor_axis, self.trigger_axis,
                self.button, self.threshold, self.trigger_sign, self.deadzone,
                self.invert, self.max_output)
        except ValueError:
            self.stop()
            self.last_joy = None
            self.edge.reset()
            return
        self.last_joy = time.monotonic()
        self.command = command
        if not self.edge.update(pressed):
            return
        if self.pending is not None or self.stop_requested:
            return
        if not self.fresh(self.last_state, self.state_timeout):
            self.get_logger().warn('No fresh Sabertooth armed state; enable ignored.')
            return
        if self.armed or self.active:
            # Also allow the joystick to stop a motor armed outside this node.
            self.pub.publish(Float32(data=0.0))
            self.active = False
            self.stop_requested = True
            self.request(False)
        elif not self.request(True):
            self.get_logger().warn('Sabertooth enable service unavailable.')

    def tick(self):
        now = time.monotonic()
        if (not self.fresh(self.last_joy, self.joy_timeout)
                or not self.fresh(self.last_state, self.state_timeout)):
            self.stop()
            self.edge.reset()
        if self.stop_requested:
            if self.pending is None and now - self.last_retry >= 0.25:
                self.last_retry = now
                self.request(False)
            return
        if self.active and self.armed and self.pending is None:
            self.pub.publish(Float32(data=float(self.command)))

    def shutdown_stop(self):
        # Do not keep publishing; the driver's watchdog handles abrupt loss.
        if self.active or self.pending is not None or self.stop_requested:
            self.pub.publish(Float32(data=0.0))
            if self.pending is None:
                self.request(False)


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = TeleopNode()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            if rclpy.ok():
                node.shutdown_stop()
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
