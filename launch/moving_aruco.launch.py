import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    pkg = get_package_share_directory('moving_aruco')
    sdf = os.path.join(pkg, 'models', 'target_box', 'model.sdf')

    world_arg = DeclareLaunchArgument(
        'world_name', default_value='maze',   # ← cambia col tuo world
        description='Nome del world Ignition Gazebo'
    )

    return LaunchDescription([
        world_arg,

        # Spawn con ros_gz_sim (Ignition), NON gazebo_ros (Classic)
        Node(
            package='ros_gz_sim',
            executable='create',
            arguments=['-file', sdf, '-name', 'target_box'],
            output='screen',
        ),

        # Nodo teleop
        Node(
            package='moving_aruco',
            executable='aruco_box_teleop',
            name='aruco_box_teleop',
            parameters=[{
                'model_name': 'target_box',
                'world_name': LaunchConfiguration('world_name'),
                'initial_x': 2.5,
                'initial_y': 2.5,
                'initial_z': 0.225,
                'update_rate': 10.0,
            }],
            output='screen',
        ),
    ])