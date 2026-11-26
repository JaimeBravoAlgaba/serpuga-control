import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration


def generate_launch_description():
    share = get_package_share_directory('serpuga_control')
    return LaunchDescription([
        DeclareLaunchArgument('joystick', default_value='true'),
        DeclareLaunchArgument('sabertooth', default_value='true'),
        DeclareLaunchArgument('port', default_value='/dev/ttyACM0'),
        DeclareLaunchArgument('device_id', default_value='0'),
        DeclareLaunchArgument('sabertooth_config',
                               default_value=os.path.join(share, 'config', 'sabertooth.yaml')),
        DeclareLaunchArgument('teleop_config',
                               default_value=os.path.join(share, 'config', 'teleop_ps4.yaml')),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(share, 'launch', 'sabertooth.launch.py')),
            condition=IfCondition(LaunchConfiguration('sabertooth')),
            launch_arguments={'port': LaunchConfiguration('port'),
                              'config': LaunchConfiguration('sabertooth_config')}.items()),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(share, 'launch', 'teleop_ps4.launch.py')),
            condition=IfCondition(LaunchConfiguration('joystick')),
            launch_arguments={'device_id': LaunchConfiguration('device_id'),
                              'config': LaunchConfiguration('teleop_config')}.items()),
    ])
