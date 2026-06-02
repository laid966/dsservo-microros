from setuptools import setup

package_name = 'servo_controller'

setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    entry_points={
        'console_scripts': [
            'servo_controller = servo_controller.servo_controller:main',
            'query_servo = servo_controller.query_servo:main',
        ],
    },
)
