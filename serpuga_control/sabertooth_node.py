"""USB driver for the first Serpuga DC motor (M1)."""
import math
import time

import rclpy
from rclpy.clock import Clock, ClockType
from rclpy.node import Node
from rclpy.executors import ExternalShutdownException
from rclpy.qos import QoSProfile, DurabilityPolicy, ReliabilityPolicy
from rcl_interfaces.msg import ParameterDescriptor
from std_msgs.msg import Bool, Float32
from std_srvs.srv import SetBool

from .sabertooth import CommandGuard, Sabertooth


class SabertoothNode(Node):
    def __init__(self):
        super().__init__('sabertooth')
        self.driver = None
        self.fault = False
        self.guard = None
        try:
            self.configure()
        except Exception:
            self.stop_and_close()
            self.destroy_node()
            raise

    def configure(self):
        def param(name, default):
            return self.declare_parameter(
                name, default, ParameterDescriptor(read_only=True)).value

        port = param('port', '/dev/ttyACM0')
        baudrate = param('baudrate', 9600)
        rate = param('update_rate_hz', 20.0)
        timeout = param('command_timeout_s', 0.3)
        arm_timeout = param('arm_timeout_s', 10.0)
        max_output = param('max_output', 0.2)
        self.watchdog_confirmed = param('hardware_timeout_confirmed', False)
        if not math.isfinite(rate) or not 5 <= rate <= 100:
            raise ValueError('update_rate_hz must be between 5 and 100')
        if timeout < 2.0 / rate:
            raise ValueError('command_timeout_s must cover at least two periods')
        self.guard = CommandGuard(max_output, timeout, arm_timeout)
        self.driver = Sabertooth(port, baudrate)
        self.driver.set_motor(1, 0)
        self.driver.set_motor(2, 0)
        qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                         durability=DurabilityPolicy.VOLATILE)
        self.armed_pub = self.create_publisher(Bool, '~/armed', qos)
        self.output_pub = self.create_publisher(Float32, '~/sent_motor1', qos)
        self.subscription = self.create_subscription(
            Float32, '~/motor1/command', self.on_command, qos)
        self.enable_service = self.create_service(SetBool, '~/enable', self.on_enable)
        self.steady_clock = Clock(clock_type=ClockType.STEADY_TIME)
        self.timer = self.create_timer(1.0 / rate, self.tick, clock=self.steady_clock)
        self.get_logger().info(f'Opened {port}; M1 disarmed. Limit: {max_output:.0%}')
        if not self.watchdog_confirmed:
            self.get_logger().warn('Set and test the DEScribe serial timeout before enabling.')

    def send(self, value):
        if self.fault:
            return False
        try:
            self.driver.set_motor(1, value)
            self.output_pub.publish(Float32(data=float(value) / 2047.0))
            return True
        except Exception as exc:
            self.fault = True
            self.guard.disarm()
            self.get_logger().error(f'Serial fault; restart required: {exc}')
            self.stop_and_close()
            return False

    def on_command(self, msg):
        if self.fault:
            return
        if not self.guard.accept(msg.data, time.monotonic()):
            if not math.isfinite(msg.data) or not -1.0 <= msg.data <= 1.0:
                self.get_logger().warn('Invalid motor command; disarmed.')
                self.send(0)

    def on_enable(self, request, response):
        if not request.data:
            self.guard.disarm()
            response.success = self.send(0)
            response.message = ('Disarmed; zero sent' if response.success
                                else 'Disarmed locally; hardware stop not confirmed')
        elif self.fault or not self.watchdog_confirmed:
            response.success = False
            response.message = 'Serial fault or hardware timeout not confirmed'
        else:
            self.guard.disarm()
            response.success = self.send(0)
            if response.success:
                self.guard.arm(time.monotonic())
            response.message = ('Armed; waiting for fresh command' if response.success
                                else 'Serial write failed')
        self.armed_pub.publish(Bool(data=self.guard.armed))
        return response

    def tick(self):
        was_armed = self.guard.armed
        value = self.guard.output(time.monotonic())
        if was_armed and not self.guard.armed:
            self.get_logger().warn('Command timeout; disarmed. Explicit enable required.')
        if not self.fault:
            self.send(value)
        self.armed_pub.publish(Bool(data=self.guard.armed))

    def stop_and_close(self):
        if self.guard is not None:
            self.guard.disarm()
        if self.driver is not None:
            try:
                self.driver.set_motor(1, 0)
            except Exception:
                pass
            finally:
                try:
                    self.driver.close()
                except Exception:
                    pass
                self.driver = None


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = SabertoothNode()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.stop_and_close()
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
