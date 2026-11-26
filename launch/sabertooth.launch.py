from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import os


def generate_launch_description():
    config = os.path.join(get_package_share_directory('serpuga_control'),
                          'config', 'sabertooth.yaml')
    return LaunchDescription([
        DeclareLaunchArgument('config', default_value=config),
        DeclareLaunchArgument('port', default_value='/dev/ttyACM0'),
        Node(package='serpuga_control', executable='sabertooth_node',
             namespace='serpuga', name='sabertooth', output='screen',
             parameters=[LaunchConfiguration('config'), {
                 'port': LaunchConfiguration('port'),
             }]),
    ])
