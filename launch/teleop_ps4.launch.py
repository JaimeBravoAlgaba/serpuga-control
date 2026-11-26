import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    config = os.path.join(get_package_share_directory('serpuga_control'),
                          'config', 'teleop_ps4.yaml')
    return LaunchDescription([
        DeclareLaunchArgument('config', default_value=config),
        DeclareLaunchArgument('device_id', default_value='0'),
        Node(package='joy', executable='game_controller_node',
             name='ps4_joy', output='screen',
             parameters=[{'device_id': ParameterValue(
                 LaunchConfiguration('device_id'), value_type=int),
                 'autorepeat_rate': 20.0, 'deadzone': 0.0,
                 'sticky_buttons': False}]),
        Node(package='serpuga_control', executable='teleop_node',
             namespace='serpuga', name='teleop', output='screen',
             parameters=[LaunchConfiguration('config')]),
    ])
