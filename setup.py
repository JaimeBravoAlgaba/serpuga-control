from setuptools import setup

package_name = 'serpuga_control'

setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', ['launch/sabertooth.launch.py', 'launch/teleop_ps4.launch.py', 'launch/serpuga.launch.py']),
        ('share/' + package_name + '/config', ['config/sabertooth.yaml', 'config/teleop_ps4.yaml']),
    ],
    install_requires=['setuptools', 'pyserial'],
    zip_safe=True,
    maintainer='Serpuga maintainers',
    maintainer_email='90116779+JaimeBravoAlgaba@users.noreply.github.com',
    description='ROS 2 Humble hardware control for Serpuga',
    license='TODO',
    entry_points={'console_scripts': [
        'sabertooth_node = serpuga_control.sabertooth_node:main',
        'teleop_node = serpuga_control.teleop_node:main',
    ]},
)
