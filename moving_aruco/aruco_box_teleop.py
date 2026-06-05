import math
import subprocess
import threading
import time

import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node


class ArucoBoxTeleop(Node):

    def __init__(self):
        super().__init__('aruco_box_teleop')

        # ── Parametri ──────────────────────────────────────────────────
        self.declare_parameter('model_name',  'target_box')
        self.declare_parameter('world_name',  'square')
        self.declare_parameter('initial_x',   2.5)
        self.declare_parameter('initial_y',   2.5)
        self.declare_parameter('initial_z',   0.225)
        self.declare_parameter('update_rate', 60.0)   # Hz timer ROS2

        self.model_name = self.get_parameter('model_name').value
        self.world_name = self.get_parameter('world_name').value
        self.x   = self.get_parameter('initial_x').value
        self.y   = self.get_parameter('initial_y').value
        self.z   = self.get_parameter('initial_z').value
        self.yaw = 0.0

        self.linear_vel  = 0.0
        self.angular_vel = 0.0

        # ── Stato condiviso tra timer e thread ─────────────────────────
        self._lock        = threading.Lock()
        self._latest_req  = None   # stringa protobuf più recente
        self._ready       = False
        self._running     = True

        # ── Subscriber ─────────────────────────────────────────────────
        self.create_subscription(Twist, 'aruco_cmd_vel', self._cmd_vel_cb, 10)

        # ── Timer ROS2: aggiorna solo la matematica della posa ─────────
        self.dt = 1.0 / self.get_parameter('update_rate').value
        self.create_timer(self.dt, self._update_pose)

        # ── Timer one-shot startup ──────────────────────────────────────
        self._startup_timer = self.create_timer(3.0, self._on_ready)

        # ── Thread background: invia le richieste a ign service ─────────
        self._send_thread = threading.Thread(
            target=self._sender_loop, daemon=True
        )
        self._send_thread.start()

        self.get_logger().info(
            f"ArucoBoxTeleop avviato — world='{self.world_name}' "
            f"model='{self.model_name}'"
        )

    # ──────────────────────────────────────────────────────────────────

    def _on_ready(self):
        self._startup_timer.cancel()
        self._ready = True
        self.get_logger().info('Teleop attivo. Usa i tasti WASD/frecce.')

    # ── Callback cmd_vel ───────────────────────────────────────────────

    def _cmd_vel_cb(self, msg: Twist):
        self.linear_vel  = msg.linear.x
        self.angular_vel = msg.angular.z
        # Log solo al primo messaggio ricevuto (debug)
        if not hasattr(self, '_got_cmd'):
            self._got_cmd = True
            self.get_logger().info(
                f'Primo cmd_vel ricevuto: lin={msg.linear.x:.2f} '
                f'ang={msg.angular.z:.2f}'
            )

    # ── Timer: integra posa e prepara la richiesta ─────────────────────

    def _update_pose(self):
        if not self._ready:
            return

        self.yaw += self.angular_vel * self.dt / 7.5
        self.x   += self.linear_vel * math.cos(self.yaw - math.pi / 2) * self.dt / 7.5
        self.y   += self.linear_vel * math.sin(self.yaw - math.pi / 2) * self.dt / 7.5

        qz = math.sin(self.yaw / 2.0)
        qw = math.cos(self.yaw / 2.0)

        req = (
            f'name: "{self.model_name}" '
            f'position: {{x: {self.x:.4f} y: {self.y:.4f} z: {self.z:.4f}}} '
            f'orientation: {{x: 0.0 y: 0.0 z: {qz:.6f} w: {qw:.6f}}}'
        )

        # Sovrascrive sempre con l'ultima posa — il thread leggerà la più recente
        with self._lock:
            self._latest_req = req

    # ── Thread background: chiama ign service (bloccante) ─────────────

    def _sender_loop(self):
        """Gira in background. Legge l'ultima posa e chiama ign service."""
        while self._running:
            with self._lock:
                req = self._latest_req
                self._latest_req = None   # consuma la richiesta

            if req is None:
                time.sleep(0.02)   # nessuna posa nuova → aspetta 20 ms
                continue

            try:
                subprocess.run(
                    [
                        'ign', 'service',
                        '-s', f'/world/{self.world_name}/set_pose',
                        '--reqtype', 'ignition.msgs.Pose',
                        '--reptype', 'ignition.msgs.Boolean',
                        '--timeout', '500',
                        '--req', req,
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=1.0,
                )
            except subprocess.TimeoutExpired:
                self.get_logger().warn(
                    'set_pose timeout', throttle_duration_sec=3.0
                )
            except FileNotFoundError:
                self.get_logger().error(
                    "Comando 'ign' non trovato.",
                    throttle_duration_sec=5.0,
                )
            except Exception as e:
                self.get_logger().warn(
                    f'set_pose errore: {e}', throttle_duration_sec=2.0
                )

    # ──────────────────────────────────────────────────────────────────

    def destroy_node(self):
        self._running = False
        self._send_thread.join(timeout=2.0)
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = ArucoBoxTeleop()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()