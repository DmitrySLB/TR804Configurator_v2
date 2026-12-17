import os
import sys
import base64
import queue
import hashlib
from PyQt6.QtWidgets import (QApplication, QMessageBox, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QGroupBox, QLabel, QLineEdit, QFileDialog,
                             QPushButton, QTabWidget, QFormLayout, QTextEdit,
                             QSpinBox, QCheckBox, QGridLayout, QSizePolicy, QFrame, QDoubleSpinBox, QComboBox)
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot, Qt, QThread, QMutex, QWaitCondition, QTimer
from PyQt6.QtGui import QFont, QIntValidator, QPalette, QColor
import paramiko
from paramiko.channel import Channel
import socket
import time
import yaml
import json

class DialogResult:
    def __init__(self):
        self.mutex = QMutex()
        self.condition = QWaitCondition()
        self.value = None

class InteractiveSSHWorker(QObject):
    log_signal = pyqtSignal(str,bool)
    buttons_state_signal = pyqtSignal(str)
    request_decision = pyqtSignal(DialogResult,str,str)
    update_entry = pyqtSignal(dict)
    finished_signal = pyqtSignal()  # Вызывается только при полном отключении
    device_status_signal = pyqtSignal(str,str)
    renderer_status_signal = pyqtSignal(int)
    timezone_status_signal = pyqtSignal(str)
    ptp_status_signal = pyqtSignal(int)

    def __init__(self,host,port,jump_flag,jump_host,jump_port,jump_user,jump_pass,user,secret):
        super().__init__()
        self.task_queue = queue.Queue()
        self.is_running = True
        self.ssh_connected = False
        self.synapse_device_status = ''
        self.dma_driver_status = ''
        self.synapse = 'synapse-device'
        self.dma_driver = 'synapse-dma-audio-driver'
        self.current_device_service = ''
        self.osname = ''

        self.jump_client = paramiko.SSHClient()
        self.jump_client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        self.client = paramiko.SSHClient()
        self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        self.jump_hostTransport = self.jump_client.get_transport()
        self.jump_hostChannel = Channel(1)
        self.jump_flg = jump_flag
        self.jump_host = jump_host
        self.jump_port = jump_port
        self.jump_user = jump_user
        self.jump_pass = jump_pass
        self.sftpTransport = self.client.get_transport()
        self.sftpClient = paramiko.SFTPClient
        self.host = host
        self.port = port
        self.username = user
        self.userpass = secret
        self.load_progress = 0
        self.file_tail = ''
        self.direction = ''
        self.ServerHostname = ''
        self.ConnectedState = False
        self.KeepAlive = 10

        self.default_settings = {'DeviceIpAddr1': "192.168.88.137", 'DeviceIpAddr2': "192.168.188.137",
                         'DHCP1': False, 'DHCP2': False,
                         'MacAddr1': f"FA:CE:80:4A:00:00",
                         'MacAddr2': f"FA:CE:80:4B:00:00",
                         'DeviceIpMask1': "255.255.255.0", 'DeviceIpMask2': "255.255.255.0",
                         'ServerIpAddrA1': "192.168.88.10", 'ServerIpAddrA2': "192.168.188.10",
                         'ServerIpAddrB1': "192.168.88.11", 'ServerIpAddrB2': "192.168.188.11",
                         'ServersIpMask1': "255.255.255.0", 'ServersIpMask2': "255.255.255.0",
                         'ServerJsonPortA': int(15351), 'ServerJsonPortB': int(15351),
                         'ServerSecureTCP': False, 'DeviceID': "TR8040000",
                         'DeviceIpGW1': "", 'DeviceIpGW2': "",
                         'TimeServers': "", 'DectActiveControl': False,
                         'AMEnabled': False,
                         'AMLevelOverflow': 0.0, 'AMNominalLevel': 0.0,
                         'AMSilenceAudioThreshold': -52.0, 'AMSilenceCountThreshold': 3000,
                         'UartUL2': False, 'UseGW4': False,
                         'OsName': ''}

        self.main_settings = {'DeviceIpAddr1': "192.168.88.137", 'DeviceIpAddr2': "192.168.188.137",
                         'DHCP1': False, 'DHCP2': False,
                         'MacAddr1': f"FA:CE:80:4A:00:00",
                         'MacAddr2': f"FA:CE:80:4B:00:00",
                         'DeviceIpMask1': "255.255.255.0", 'DeviceIpMask2': "255.255.255.0",
                         'ServerIpAddrA1': "192.168.88.10", 'ServerIpAddrA2': "192.168.188.10",
                         'ServerIpAddrB1': "192.168.88.11", 'ServerIpAddrB2': "192.168.188.11",
                         'ServersIpMask1': "255.255.255.0", 'ServersIpMask2': "255.255.255.0",
                         'ServerJsonPortA': int(15351), 'ServerJsonPortB': int(15351),
                         'ServerSecureTCP': False, 'DeviceID': "TR8040000",
                         'DeviceIpGW1': "", 'DeviceIpGW2': "",
                         'TimeServers': "", 'DectActiveControl': False,
                         'AMEnabled': False,
                         'AMLevelOverflow': 0.0, 'AMNominalLevel': 0.0,
                         'AMSilenceAudioThreshold': -52.0, 'AMSilenceCountThreshold': 3000,
                         'UartUL2': False, 'UseGW4': False,
                         'OsName': ''}
        self.current_settings = {'DeviceIpAddr1': '', 'DeviceIpAddr2': '',
                            'DHCP1': False, 'DHCP2': False,
                            'MacAddr1': '', 'MacAddr2': '',
                            'DeviceIpMask1': '', 'DeviceIpMask2': '',
                            'ServerIpAddrA1': '', 'ServerIpAddrA2': '',
                            'ServerIpAddrB1': '', 'ServerIpAddrB2': '',
                            'ServersIpMask1': '', 'ServersIpMask2': '',
                            'ServerJsonPortA': 0, 'ServerJsonPortB': 0,
                            'DeviceID': '', 'ServerSecureTCP': False,
                            'DeviceIpGW1': '', 'DeviceIpGW2': '',
                            'TimeServers': '', 'DectActiveControl': False,
                            'AMEnabled': False,
                            'AMLevelOverflow': 0.0, 'AMNominalLevel': 0.0,
                            'AMSilenceAudioThreshold': -52.0, 'AMSilenceCountThreshold': 3000,
                            'UartUL2': False, 'UseGW4': False,
                            'OsName': ''}

    def connect(self, host=None,port=None, jump_flag=None, jump_host=None, jump_port=None, jump_user=None,
                jump_pass=None, user=None, secret=None):
        self.username = user if user is not None else self.username
        self.userpass = secret if user is not None else self.userpass
        self.host = host if host is not None else self.host
        self.port = port if port is not None else self.port
        self.jump_flg = jump_flag if jump_flag is not None else self.jump_flg
        self.jump_host = jump_host if jump_host is not None else self.jump_host
        self.jump_port = jump_port if jump_port is not None else self.jump_port
        self.jump_user = jump_user if jump_user is not None else self.jump_user
        self.jump_pass = jump_pass if jump_pass is not None else self.jump_pass
        self.send_log_string(f"Starting ssh({self.username})")
        if self.jump_flg:
            self.send_log_string(f"Connecting via jump host {self.jump_host}")
            self.send_log_string(f"[Local]--->ssh--->")
            try:
                self.jump_client.connect(hostname=self.jump_host, username=self.jump_user, password=self.jump_pass, port=self.jump_port,
                                       timeout=10)
            except Exception as exc:
                self.send_log_string(f"Can't connect to Jump host. {exc}")
            else:
                self.send_log_string(f"[Local]--->ssh--->{self.jump_host}--->",True)
                try:
                    self.jump_hostTransport = self.jump_client.get_transport()
                    self.jump_hostChannel = self.jump_hostTransport.open_channel("direct-tcpip", (self.host, self.port),
                                                                                 (self.jump_host, self.port), timeout=10)
                except Exception as exc:
                    self.send_log_string(f"Can't create channel to host. {exc}")
                else:
                    self.send_log_string(f"[Local]--->ssh--->{self.jump_host}--->tunnel--->",True)
                    try:
                        self.client.connect(hostname=self.host, username=self.username, password=self.userpass, sock=self.jump_hostChannel,
                                            timeout=10)
                    except Exception as exc:
                        self.send_log_string(f"Can't connect via jump host. {exc}")
                    else:
                        self.client.get_transport().set_keepalive(self.KeepAlive)
                        self.send_log_string(f"[Local]--->ssh--->{self.jump_host}--->tunnel--->ssh--->[device]",True)

        else:
            try:
                self.client.connect(hostname=self.host, username=self.username, password=self.userpass, timeout=10)
            except Exception as exc:
                self.send_log_string(f"Can't connect. {exc}")
                self.client.close()
            else:
                self.client.get_transport().set_keepalive(self.KeepAlive)

    def close(self):
        if self.jump_flg:
            self.jump_client.close()
        self.client.close()
        self.ServerHostname = ''
        self.send_log_string(f"Closed ssh({self.username})")

    def check_connected(self):
        try:
            if self.client is not None:
                transport = self.client.get_transport()
                if transport is not None:
                    output = transport.is_active()
                    self.ConnectedState = output
                else:
                    output = False
                    self.ConnectedState = False
            else:
                output = False
                self.ConnectedState = False
            return output
        except Exception as exc:
            self.ConnectedState = False
            return False

    def send_command(self, command, sudo=False, inputs=None,time_out=None):
        if inputs is None:
            inputs = []
        command = 'sudo -S ' + command if sudo else command
        stdin, stdout, stderr = self.client.exec_command(command,timeout=time_out)
        if sudo:
            stdin.write(self.userpass + '\n')
            stdin.flush()
        for i in inputs:
            stdin.write(i + '\n')
            stdin.flush()
            time.sleep(0.5)
        output = stdout.read().decode('utf-8', errors='ignore')
        errors = stderr.read().decode('utf-8', errors='ignore')
        if self.client.get_transport().is_active():
            if not sudo:
                out_string = output + '\n' + errors
            else:
                out_string = output if output != '' else errors
            return out_string
        else:
            return 'Connection lost' + '\n'

    def connect_sftp(self, host=None,port=None, jump_flag=None, jump_host=None, jump_port=None, jump_user=None,
                jump_pass=None, user=None, secret=None):
        self.username = user if user is not None else self.username
        self.userpass = secret if user is not None else self.userpass
        self.host = host if host is not None else self.host
        self.port = port if port is not None else self.port
        self.jump_flg = jump_flag if jump_flag is not None else self.jump_flg
        self.jump_host = jump_host if jump_host is not None else self.jump_host
        self.jump_port = jump_port if jump_port is not None else self.jump_port
        self.jump_user = jump_user if jump_user is not None else self.jump_user
        self.jump_pass = jump_pass if jump_pass is not None else self.jump_pass
        self.send_log_string(f"Opening sFTP")
        if self.jump_flg:
            self.send_log_string(f"Connecting via jump host {self.jump_host}")
            self.send_log_string(f"[Local]--->ssh--->")
            try:
                self.jump_client.connect(hostname=self.jump_host, username=self.jump_user, password=self.jump_pass, port=self.jump_port,
                                       timeout=10)
            except Exception as exc:
                self.send_log_string(f"Can't connect to Jump host. {exc}")
            else:
                self.send_log_string(f"[Local]--->ssh--->{self.jump_host}--->", True)
                try:
                    self.jump_hostTransport = self.jump_client.get_transport()
                    self.jump_hostChannel = self.jump_hostTransport.open_channel("direct-tcpip", (self.host, self.port),
                                                                                 (self.jump_host, self.port), timeout=10)
                except Exception as exc:
                    self.send_log_string(f"Can't create channel to host. {exc}")
                else:
                    self.send_log_string(f"[Local]--->ssh--->{self.jump_host}--->tunnel--->", True)
                    try:
                        self.sftpTransport = paramiko.Transport(sock=self.jump_hostChannel)
                        self.sftpTransport.connect(username=self.username, password=self.userpass)
                        self.sftpClient = paramiko.SFTPClient.from_transport(self.sftpTransport)
                    except Exception as exc:
                        self.send_log_string(f"Can't connect via jump host. {exc}")
                    else:
                        self.send_log_string(f"[Local]--->ssh--->{self.jump_host}--->tunnel--->sftp--->[device]",True)
        else:
            self.sftpTransport = paramiko.Transport((self.host, self.port))
            self.sftpTransport.connect(username=self.username, password=self.userpass)
            self.sftpClient = paramiko.SFTPClient.from_transport(self.sftpTransport)

    def send_sftp(self, file_name,dest_dir=None):
        head, tail = os.path.split(file_name)
        self.file_tail = tail
        if dest_dir == None:
            dest_dir = f'/home/{self.username}/'
        try:
            self.load_progress = 0
            self.direction = "Sending"
            self.sftpClient.put(localpath=file_name, remotepath=f'{dest_dir}{tail}', callback=self.status_transmit_sftp)
            self.send_log_string(f"Sending {tail} file ... 100%",True)
        except Exception as exc:
            self.send_log_string(f"No send...Problem {exc}")
        else:
            self.send_log_string(f"File {tail} transmitted OK")
            return 1

    def receive_sftp(self, file_name,dest_dir=None):
        head, tail = os.path.split(file_name)
        self.file_tail = tail
        if dest_dir == None:
            dest_dir = f'./'
        if not os.path.exists(dest_dir):
            os.makedirs(dest_dir)
        try:
            self.load_progress = 0
            self.direction = 'Receiving'
            self.sftpClient.get(remotepath=file_name,localpath=f'{dest_dir}{tail}', callback=self.status_transmit_sftp)
            self.send_log_string(f"Receiving {tail} file ... 100%", True)
        except Exception as exc:
            self.send_log_string(f"No receive...Problem {exc}")
        else:
            self.send_log_string(f"File {tail} received OK")
            return 1

    def status_transmit_sftp(self,current,total):
        proc = current*100//total
        if proc != self.load_progress:
            self.send_log_string(f"{self.direction} {self.file_tail} file ... {current*100//total}%", True)
            self.load_progress = proc

    def close_sftp(self):
        if self.check_connected():
            if self.jump_flg:
                self.jump_client.close()
            self.sftpTransport.close()
            self.send_log_string(f"Closed sFTP", False)

    def add_task(self, task_name,**kwargs):
        """Метод вызывается из GUI-потока для добавления задачи в очередь"""
        self.task_queue.put((task_name,kwargs))

    def stop(self):
        """Метод для полной остановки потока при дисконнекте"""
        self.is_running = False
        self.task_queue.put("EXIT")  # Толкаем поток, чтобы он вышел из ожидания .get()

    def run_loop(self):
        """Бесконечный цикл обработки команд в QThread"""

        self.buttons_state_signal.emit('connecting')
        self.connect()
        if not self.check_connected():
            self.stop()
        else:
            self.get_device_info()
            self.get_device_settings()
            self.buttons_state_signal.emit('connected')
        # ГЛАВНЫЙ ЦИКЛ ПОТОКА
        while self.is_running:
            try:
                # Поток блокируется (спит) здесь, пока в очереди ничего нет.
                # timeout нужен, чтобы поток мог периодически проверять флаг self.is_running
                task, kwargs = self.task_queue.get(timeout=1.0)

                if task == "EXIT":
                    break

                # Обработка команд
                self.execute_command(task,kwargs=kwargs)

                # Сообщаем очереди, что задача успешно обработана
                self.task_queue.task_done()

            except queue.Empty:
                # Сюда заходим раз в секунду, если очередь пуста. Просто идем на новый круг.
                continue

        # Выход из цикла — закрываем сессию
        try:
            self.close_sftp()
        except:
            ...
        try:
            self.close()
        except:
            ...
        self.buttons_state_signal.emit('disconnected')
        self.finished_signal.emit()

    def send_log_string(self,text,change_last_line = False):
        self.log_signal.emit(text,change_last_line)

    def execute_command(self, task, kwargs=None):
        if kwargs is None:
            kwargs = {}
        if self.check_connected():
            try:
                if task == "read_settings":
                    self.get_device_settings()

                elif task == "update_start":
                    self.send_log_string("Update start.")

                elif task == "update_finish":
                    self.send_log_string("Update finish. Reboot is needed")

                elif task == "check_enabled_device":
                    status1, _ = self.get_service_status(self.synapse)
                    status2, _ = self.get_service_status(self.dma_driver)
                    self.current_device_service = ''
                    if status1 == 'enabled' and status2 != 'enabled':
                        self.current_device_service = self.synapse
                    elif status1 != 'enabled' and status2 == 'enabled':
                        self.current_device_service = self.dma_driver

                elif task == "restart_service":
                    if self.current_device_service != '':
                        service = 'Synapse device' if self.current_device_service == self.synapse else 'AES67 device'
                        self.send_log_string(f"{service} is restarting...")
                        self.send_command(f'systemctl restart {self.current_device_service}', True)
                        self.add_task("status_service")

                elif task == "stop_service":
                    if self.current_device_service != '':
                        service = 'Synapse device' if self.current_device_service == self.synapse else 'AES67 device'
                        self.send_log_string(f"{service} is stopping...")
                        self.send_command(f'systemctl stop {self.current_device_service}',True)
                        self.add_task("status_service")

                elif task == "status_service":
                    if self.current_device_service != '':
                        service = 'Synapse device' if self.current_device_service == self.synapse else 'AES67 device'
                        if self.current_device_service != '':
                            status = self.send_command(f'systemctl status {self.current_device_service} | grep "Active:"',True).strip()
                            self.send_log_string(f'{service}: {status}')

                elif task == "reboot_device":
                    if self.ask_user_dialog("Device rebooting","Reboot device?"):
                        self.send_log_string(f"Checking FS before reboot. Please wait")
                        self.send_command("rm /home/ubuntu/partition_extended", False)
                        self.send_command("mount -o remount,ro /", True)
                        self.send_command("fsck -y /dev/mmcblk0p2", True)
                        self.send_log_string(f"Rebooting")
                        self.send_command("reboot", True)
                        self.add_task("EXIT")

                elif task == "update_netplan":
                    self.update_netplan()

                elif task == "update_chrony":
                    self.update_chrony()

                elif task == "update_device_config":
                    self.update_device_config()

                elif task == "repair_partition":
                    self.send_log_string(f"Start repair root partition.")
                    cmd = f"bash -c 'rm /etc/.partition_extended /home/ubuntu/partition_extended'"
                    self.send_command(cmd, True)
                    cmd = f"bash -c 'mount -o remount,ro / ; e2fsck -f -y /dev/mmcblk0p2 ; mount -o remount,rw /'"
                    self.send_command(cmd, True)
                    cmd = f"bash -c 'growpart /dev/mmcblk0 2 -v -u off ; partx -u /dev/mmcblk0 ; resize2fs /dev/mmcblk0p2'"
                    self.send_command(cmd, True)
                    self.send_log_string(f"Finish repair root partition.")

                elif task == "update_firmware":
                    self.update_firmware(**kwargs)

                elif task == "set_device_mode":
                    self.set_new_device_mode(**kwargs)

                elif task == "set_renderer":
                    self.set_new_renderer(**kwargs)

                elif task == "get_license":
                    self.get_hwinfo_file(**kwargs)

                elif task == "send_license":
                    self.send_license_file(**kwargs)

                elif task == "delete_license":
                    self.delete_license_file()

                elif task == "set_timezone":
                    self.set_timezone(**kwargs)

                elif task == "set_ptp_mode":
                    self.set_ptp_mode(**kwargs)

            except (paramiko.SSHException, socket.error, Exception) as e:
                self.handle_critical_error(f"Потеряно соединение SSH при выполнении '{task}': {e}")
        else:
            self.add_task('EXIT')

    def handle_critical_error(self, error_message):
        """Метод для безопасной остановки воркера при аварии"""
        self.is_running = False  # Останавливаем цикл while
        self.add_task('EXIT')

    def update_netplan(self):
        self.send_log_string(f"Changing netplan.")
        netplan_lst = self.send_command("ls /etc/netplan", True).splitlines()
        netplan_lst = [i for i in netplan_lst if i.endswith('.yaml')]
        if self.main_settings['ServersIpMask1'] != '' and self.main_settings['ServerIpAddrA1'] != '':
            srv_bin_mask1 = [int(i) for i in self.main_settings['ServersIpMask1'].split('.')]
            srv_net_address1 = [int(i) for i in self.main_settings['ServerIpAddrA1'].split('.')]
            srv_net_address1 = list(map(lambda x, y: x & y, srv_bin_mask1, srv_net_address1))
            srv_sum_mask1 = sum(bin(int(i)).count('1') for i in self.main_settings['ServersIpMask1'].split('.'))
            srv_net_address1 = f'{".".join(map(str, srv_net_address1))}/{srv_sum_mask1}'
        else:
            srv_net_address1 = '0.0.0.0/0'
        if self.main_settings['ServersIpMask2'] != '' and self.main_settings['ServerIpAddrA2'] != '':
            srv_bin_mask2 = [int(i) for i in self.main_settings['ServersIpMask2'].split('.')]
            srv_net_address2 = [int(i) for i in self.main_settings['ServerIpAddrA2'].split('.')]
            srv_net_address2 = list(map(lambda x, y: x & y, srv_bin_mask2, srv_net_address2))
            srv_sum_mask2 = sum(bin(int(i)).count('1') for i in self.main_settings['ServersIpMask2'].split('.'))
            srv_net_address2 = f'{".".join(map(str, srv_net_address2))}/{srv_sum_mask2}'
        else:
            srv_net_address2 = '0.0.0.0/0'
        mask1 = sum(bin(int(i)).count('1') for i in self.main_settings['DeviceIpMask1'].split('.'))
        mask2 = sum(bin(int(i)).count('1') for i in self.main_settings['DeviceIpMask2'].split('.'))
        if self.main_settings['DeviceIpAddr1'] != '':
            ip1_and_mask1 = str(f"{self.main_settings['DeviceIpAddr1']}/{mask1}")
        else:
            ip1_and_mask1 = ""
        if self.main_settings['DeviceIpAddr2'] != '':
            ip2_and_mask2 = str(f"{self.main_settings['DeviceIpAddr2']}/{mask2}")
        else:
            ip2_and_mask2 = ""
        for i in netplan_lst:
            filename = i
            dir = '/etc/netplan/'
            netplan = self.convert_from_yaml(self.send_command(f"cat /etc/netplan/{i}", True))
            aname = 'eth0'
            if aname in netplan['network']['ethernets'].keys():
                netplan['network']['ethernets'][aname]['optional'] = True
                if 'gateway4' in netplan['network']['ethernets'][aname]:
                    del netplan['network']['ethernets'][aname]['gateway4']
                if 'routes' in netplan['network']['ethernets'][aname]:
                    del netplan['network']['ethernets'][aname]['routes']
                if 'routing-policy' in netplan['network']['ethernets'][aname]:
                    del netplan['network']['ethernets'][aname]['routing-policy']
                netplan['network']['ethernets'][aname]['macaddress'] = self.main_settings['MacAddr1']
                netplan['network']['ethernets'][aname]['addresses'] = ip1_and_mask1.split()
                if self.main_settings['DHCP1'] == True and self.main_settings['DeviceIpAddr1'] == '':
                    del netplan['network']['ethernets'][aname]['addresses']
                netplan['network']['ethernets'][aname]['dhcp4'] = self.main_settings['DHCP1']
                if self.main_settings['DeviceIpGW1'] != "":
                    if self.main_settings['UseGW4']:
                        netplan['network']['ethernets'][aname]['gateway4'] = self.main_settings['DeviceIpGW1']
                    else:
                        new_gw = [{'to': srv_net_address1, 'via': self.main_settings['DeviceIpGW1']}]
                        netplan['network']['ethernets'][aname]['routes'] = new_gw
            aname = 'eth1'
            if aname in netplan['network']['ethernets'].keys():
                netplan['network']['ethernets'][aname]['optional'] = True
                if 'gateway4' in netplan['network']['ethernets'][aname]:
                    del netplan['network']['ethernets'][aname]['gateway4']
                if 'routes' in netplan['network']['ethernets'][aname]:
                    del netplan['network']['ethernets'][aname]['routes']
                if 'routing-policy' in netplan['network']['ethernets'][aname]:
                    del netplan['network']['ethernets'][aname]['routing-policy']
                netplan['network']['ethernets'][aname]['macaddress'] = self.main_settings['MacAddr2']
                netplan['network']['ethernets'][aname]['addresses'] = ip2_and_mask2.split()
                if self.main_settings['DHCP2'] == True and self.main_settings['DeviceIpAddr2'] == '':
                    del netplan['network']['ethernets'][aname]['addresses']
                netplan['network']['ethernets'][aname]['dhcp4'] = self.main_settings['DHCP2']
                if self.main_settings['DeviceIpGW2'] != "":
                    if self.main_settings['UseGW4']:
                        netplan['network']['ethernets'][aname]['gateway4'] = self.main_settings['DeviceIpGW2']
                    else:
                        new_gw = [{'to': srv_net_address2, 'via': self.main_settings['DeviceIpGW2']}]
                        netplan['network']['ethernets'][aname]['routes'] = new_gw
            new = self.convert_to_yaml(netplan)
            self.send_log_string(f"Writing {i}... ")
            self.send_command(f'mv {dir}{filename} {dir}{filename}.bak', True)
            self.file_to_device(new, filename, dir)
            self.send_log_string(f"Writing {i}... Done",True)

    def update_chrony(self):
        self.send_log_string(f"Changing time sync.")
        servers = [i for i in self.main_settings['TimeServers'] if i != '']
        chrony_dir = self.send_command("ls /etc/chrony", True).splitlines()
        filename = 'chrony.conf'
        dir = '/etc/chrony/'
        if filename in chrony_dir:
            chrony_file = self.send_command(f"cat {dir}{filename}", True).splitlines()
            new_list = list()
            for i in chrony_file:
                if i.startswith('server') or i.startswith('#Synapse'):
                    continue
                else:
                    new_list.append(i)
            chrony_file = new_list
            chrony_file.append("#Synapse")
            for i in servers:
                chrony_file.append(f'server {i}')
            new = '\n'.join(chrony_file)
            self.send_log_string(f"Writing {filename}... ")
            self.send_command(f'mv {dir}{filename} {dir}{filename}.bak', True)
            self.file_to_device(new, filename, dir)
            self.send_log_string(f"Writing {filename}... Done",True)
            self.send_log_string(f"Restarting timemaster.")
            self.send_command(f"systemctl restart timemaster", True)
            self.send_log_string(self.send_command(f"systemctl status timemaster | grep 'Active'",
                                                 False).strip())
        else:
            self.send_log_string(f"No chrony, changing timesyncd.")
            timesync_dir = self.send_command("ls /etc/systemd", True).splitlines()
            filename = 'timesyncd.conf'
            dir = '/etc/systemd/'
            if filename in timesync_dir:
                timesync_file = self.send_command(f"cat {dir}{filename}", True).splitlines()
                servers = ' '.join(servers)
                for i in timesync_file:
                    if i.startswith('NTP=') or i.startswith('#NTP='):
                        if servers == '':
                            timesync_file[timesync_file.index(i)] = f'#NTP='
                        else:
                            timesync_file[timesync_file.index(i)] = f'NTP={servers}'
                    elif i.startswith('FallbackNTP'):
                        timesync_file[timesync_file.index(i)] = '#FallbackNTP='
                new = '\n'.join(timesync_file)
                self.send_log_string(f"Writing {filename}... ")
                self.send_command(f'mv {dir}{filename} {dir}{filename}.bak', True)
                self.file_to_device(new, filename, dir)
                self.send_log_string(f"Writing {filename}... Done",True)
                self.send_log_string(f"Restarting timesyncd.")
                self.send_command(f"systemctl restart systemd-timesyncd", True)
                self.send_log_string(self.send_command(f"systemctl status systemd-timesyncd | grep 'Active'",
                                                     False).strip())

    def update_device_config(self):
        self.send_log_string(f"Changing synapse-device settings.")
        device_dir = self.send_command("ls /usr/share/synapse/device/storage", True).splitlines()
        dir = '/usr/share/synapse/device/storage/'
        filename = 'ConnectionInfo-ConnectionInfo0.json'
        if filename in device_dir:
            connection_info_file = self.convert_from_json(self.send_command(f"cat {dir}{filename}", True))
            connection_info_file['value']['self_ip_addr'] = self.main_settings['DeviceIpAddr1']
            connection_info_file['value']['self_ip_addr2'] = self.main_settings['DeviceIpAddr2']
            connection_info_file['value']['server_ip_addr'] = self.main_settings['ServerIpAddrA1']
            connection_info_file['value']['server_ip_addr2'] = self.main_settings['ServerIpAddrA2']
            connection_info_file['value']['server_b_ip_addr'] = self.main_settings['ServerIpAddrB1']
            connection_info_file['value']['server_b_ip_addr2'] = self.main_settings['ServerIpAddrB2']
            connection_info_file['value']['server_tcp_port'] = self.main_settings['ServerJsonPortA']
            connection_info_file['value']['server_b_tcp_port'] = self.main_settings['ServerJsonPortB']
            connection_info_file['value']['server_secure_tcp'] = self.main_settings['ServerSecureTCP']
            connection_info_file = self.convert_to_json(connection_info_file)
            self.send_log_string(f"Writing {filename}... ")
            self.file_to_device(connection_info_file, filename, dir)
            self.send_log_string(f"Writing {filename}... Done",True)
        filename = 'DeviceInfo-DeviceInfo.json'
        if filename in device_dir:
            connection_info_file = self.convert_from_json(self.send_command(f"cat {dir}{filename}", True))
            connection_info_file['value']['unique_unit_id'] = self.main_settings['DeviceID']
            if 'uart_path' in connection_info_file['value'].keys():
                connection_info_file['value']['uart_path'] = '/dev/ttyUL2' if self.main_settings['UartUL2'] else '/dev/ttyPS1'
            if 'device_version' in connection_info_file['value'].keys():
                if not 'HwFirmware' in connection_info_file['value']['device_version']:
                    connection_info_file['value']['device_version']['HwFirmware'] = ''
            connection_info_file = self.convert_to_json(connection_info_file)
            self.send_log_string(f"Writing {filename}... ")
            self.file_to_device(connection_info_file, filename, dir)
            self.send_log_string(f"Writing {filename}... Done",True)
        filename = 'DeviceData-DeviceData0.json'
        if filename in device_dir:
            connection_info_file = self.convert_from_json(self.send_command(f"cat {dir}{filename}", True))
            connection_info_file['value']['dect_active_control'] = self.main_settings['DectActiveControl']
            connection_info_file = self.convert_to_json(connection_info_file)
            self.send_log_string(f"Writing {filename}... ")
            self.file_to_device(connection_info_file, filename, dir)
            self.send_log_string(f"Writing {filename}... Done",True)
        filename = 'LocalAudioMetersData-LocalAudioMetersData.json'
        if filename in device_dir:
            connection_info_file = self.convert_from_json(self.send_command(f"cat {dir}{filename}", True))
            connection_info_file['value']['Enabled'] = self.main_settings['AMEnabled']
            connection_info_file['value']['Config']['SilenceAudioThreshold'] = self.main_settings['AMSilenceAudioThreshold']
            connection_info_file['value']['Config']['SilenceCountThreshold'] = self.main_settings['AMSilenceCountThreshold']
            connection_info_file = self.convert_to_json(connection_info_file)
            self.send_log_string(f"Writing {filename}... ")
            self.file_to_device(connection_info_file, filename, dir)
            self.send_log_string(f"Writing {filename}... Done",True)
        # Change hostname data
        dir = '/etc/'
        filename = 'hostname'
        self.send_log_string(f"Changing hostname.")
        cur_hostname = self.send_command(f"cat {dir}{filename}", True).replace('\n', '')
        self.send_log_string(f"Writing {filename}... ")
        self.file_to_device(self.main_settings['DeviceID'], filename, dir)
        self.send_log_string(f"Writing {filename}... Done",True)
        filename = 'hosts'
        cur_hosts = self.send_command(f"cat {dir}{filename}", True)
        self.send_log_string(f"Writing {filename}... ")
        new_hosts = cur_hosts.replace(cur_hostname, self.main_settings['DeviceID'])
        self.file_to_device(new_hosts, filename, dir)
        self.send_log_string(f"Writing {filename}... Done",True)

    def get_device_info(self):
        try:
            self.send_log_string(f"Device checking")
            self.netplan_checker()
            self.send_log_string(f"Getting device info. Please wait...")
            self.osname = self.send_command('. /etc/os-release && echo "$PRETTY_NAME"').strip()
            self.send_log_string(self.osname)
            settings = self.convert_from_json(
                self.send_command('cat /usr/share/synapse/device/storage/DeviceInfo-DeviceInfo.json'))
            status = "ID: " + self.get_from_dict(settings['value'], 'unique_unit_id', '')
            self.send_log_string(status)
            if 'device_version' in settings['value'].keys():
                status = "Device version: " + self.get_from_dict(settings['value']['device_version'],
                                                                          'BuildVersion', '')
                self.send_log_string(status)
                status = "Boot version: " + self.get_from_dict(settings['value']['device_version'],
                                                                        'HwFirmware', '')
                self.send_log_string(status)
            if not 'sysrq-trigger' in self.send_command("ls /proc | grep sysrq-trigger").split('\n'):
                self.send_log_string(f"Sysrq status: no. Boot update is needed")
            else:
                self.send_log_string(f"Sysrq status: ok")
            size = self.send_command("lsblk | grep 'mmcblk0 '").strip().split(' ')
            size = ''.join([i for i in size if 'G' in i])
            status = f"SD-card capacity: {size}"
            self.send_log_string(status)
            root_part = self.send_command("df -h | grep '/dev/root '").strip().split(' ')
            root_part = [i for i in root_part if i != '']
            status = f"Root partition capacity: {root_part[1]} ({root_part[3]} free)"
            self.send_log_string(status)
            img_version = self.send_command("cat /home/ubuntu/img_version").strip().splitlines()
            img_version = ''.join([i for i in img_version if not i.startswith('cat: ')])
            status = f"Image version: {img_version}"
            self.send_log_string(status)
            self.send_log_string('Timezone is reading')
            self.get_current_timezone()
            self.send_log_string('Renderer is reading')
            self.get_renderer()
            self.send_log_string('Service status is reading')
            self.get_device_mode()
            self.get_ptp_mode()
            if not self.check_sd_write():
                self.send_log_string(f"SD card write error is detected")
        except Exception as exc:
            self.send_log_string(f"Problem: {exc}")

    def get_service_status(self,service_name):
        status1 = self.send_command(f"systemctl is-enabled {service_name}").strip()
        status2 = self.send_command(f"systemctl is-active {service_name}").strip()
        cmd = f'bash -c "ls /lib/systemd/system/ | grep {service_name} > /dev/null 2>&1 ; echo $?"'
        is_installed = True if self.send_command(cmd,True).strip() == '0' else False
        if not is_installed and status1 == 'masked':
            self.send_command(f'systemctl unmask {service_name}',True)
            status1 = self.send_command(f"systemctl is-enabled {service_name}").strip()
        status1 = 'not-found' if status1 not in ('enabled','disabled','masked') else status1
        return status1,status2

    def get_current_timezone(self):
        date = self.send_command('date +%z').strip()[0:3]
        timezone = f"UTC{date}"
        self.timezone_status_signal.emit(timezone)

    def get_renderer(self):
        render = 2 if self.send_command(f'systemctl is-active systemd-networkd').strip() == 'active' else 1
        self.renderer_status_signal.emit(render)

    def get_device_mode(self):
        self.synapse_device_status,_ = self.get_service_status(self.synapse)
        self.dma_driver_status,_ = self.get_service_status(self.dma_driver)
        if self.synapse_device_status == 'enabled':
            self.current_device_service = self.synapse
            if self.dma_driver_status not in ('masked','not-found'):
                self.send_log_string('DMA driver not masked, fixing')
                self.send_command(f'bash -c "systemctl disable {self.dma_driver} ; systemctl mask {self.dma_driver}"',True)
        elif self.dma_driver_status == 'enabled':
            self.current_device_service = self.dma_driver
            if self.synapse_device_status not in ('masked','not-found'):
                self.send_log_string('Synapse device not masked, fixing')
                self.send_command(f'bash -c "systemctl disable {self.synapse} ; systemctl mask {self.synapse}"', True)
        self.synapse_device_status,status = self.get_service_status(self.synapse)
        self.send_log_string(f'Synapse status: {self.synapse_device_status} - {status}')
        self.dma_driver_status,status = self.get_service_status(self.dma_driver)
        self.send_log_string(f'AES67 status: {self.dma_driver_status} - {status}')
        self.device_status_signal.emit(self.synapse_device_status,self.dma_driver_status)

    def get_ptp_mode(self):
        cmd = f"[ \"$(grep -cE '^[[:space:]]*#[[:space:]]*(\[ptp_domain |interfaces |delay )' /etc/linuxptp/timemaster.conf)\" -ne 3 ] ; echo $?"
        self.ptp_status_signal.emit(int(self.send_command(f'bash -c "{self.convert_to_base64(cmd)}"').strip()))

    def get_from_dict(self, dictionary=None, dict_key='', default=''):
        if dictionary is None:
            dictionary = dict()
        result = dictionary.get(dict_key, default)
        if not dict_key in dictionary:
            self.send_log_string(f'Missed {dict_key}. Full update is required')
        return result

    def netplan_checker(self):
        self.send_log_string("Checking netplan files.")
        ethernets = (('eth0', '10-eth0.yaml'), ('eth1', '20-eth1.yaml'))
        renderer = 'NetworkManager' if 'NetworkManager' in self.send_command('ls /usr/sbin/',
                                                                                True).splitlines() else 'networkd'
        netplan_lst = self.send_command("ls /etc/netplan", True).splitlines()
        netplan_lst = [i for i in netplan_lst if i.endswith('.yaml')]
        netplan_len = len(netplan_lst)
        if netplan_len == 2 and '10-eth0.yaml' in netplan_lst and '20-eth1.yaml' in netplan_lst:
            self.send_log_string("Netplan files are OK.")
        elif netplan_len == 0:
            self.send_log_string("No netplan files detected.")
            self.file_to_device(self.convert_to_yaml(self.generate_default_netplan(0, renderer)), '10-eth0.yaml', '/etc/netplan/')
            self.file_to_device(self.convert_to_yaml(self.generate_default_netplan(1, renderer)), '20-eth1.yaml', '/etc/netplan/')
            self.send_log_string("New netplan generated.")
        else:
            self.send_log_string(f"Repair netplan files.")
            try_convert = False
            if netplan_len > 2:
                if self.ask_user_dialog("Netplan problem",'Too much netplan files detected.\n'
                                                          'Press "Yes" to try repair.\n'
                                                          'Auto "No" in 30 seconds'):
                    try_convert = True
                    self.send_log_string("Trying to repair files.")
                else:
                    if self.ask_user_dialog("Netplan problem",'Make default netplan?.\n'
                                                          'Auto "No" in 30 seconds'):
                        for i in netplan_lst:
                            self.send_command(f'mv /etc/netplan/{i} /etc/netplan/{i}.bak', True)
                        self.file_to_device(self.convert_to_yaml(self.generate_default_netplan(0, renderer)), '10-eth0.yaml',
                                       '/etc/netplan/')
                        self.file_to_device(self.convert_to_yaml(self.generate_default_netplan(1, renderer)), '20-eth1.yaml',
                                       '/etc/netplan/')
                        self.send_log_string("New netplan generated.")
            if netplan_len < 3 or try_convert:
                for i in netplan_lst:
                    netplan_dict = self.convert_from_yaml( self.send_command(f"cat /etc/netplan/{i}", False))
                    for num in range(0, 2):
                        new_netplan = self.generate_default_netplan(num, renderer)
                        if ethernets[num][0] in netplan_dict['network']['ethernets']:
                            new_netplan['network']['ethernets'][ethernets[num][0]] = \
                            netplan_dict['network']['ethernets'][ethernets[num][0]]
                            self.send_command(f'mv /etc/netplan/{i} /etc/netplan/{i}.bak', True)
                            self.file_to_device(self.convert_to_yaml(new_netplan), ethernets[num][1], '/etc/netplan/')
            self.send_log_string("Done.")

    def generate_default_netplan(self, eth=0, renderer='networkd'):
        kor = (('eth0', '192.168.88.137/24', 'FA:CE:80:4A:00:00'), ('eth1', '192.168.188.137/24', 'FA:CE:80:4B:00:00'))
        default_netplan = {'network': {'ethernets': {
            kor[eth][0]: {'addresses': [kor[eth][1]], 'dhcp4': False, 'macaddress': kor[eth][2], 'optional': True}},
                                       'renderer': renderer,
                                       'version': 2}}
        return default_netplan

    def get_device_settings(self):
        self.send_log_string("Getting device settings. Please wait...",False)
        try:
            path = '/etc/netplan/'
            lst_files = [i for i in self.send_command(f"ls {path}").split('\n') if i[-5:] == '.yaml']
            for i in lst_files:
                cur_netplan_file = self.convert_from_yaml(self.send_command(f"cat {path}{i}",True))
                aname = 'eth0'
                if aname in cur_netplan_file['network']['ethernets']:
                    if 'addresses' in cur_netplan_file['network']['ethernets'][aname]:
                        addr = str(cur_netplan_file['network']['ethernets'][aname]['addresses'])
                        addr = addr[addr.find("'") + 1:]
                        mask = addr[addr.find("/"):addr.find("'")]
                        addr = addr[:addr.find('/')]
                    else:
                        addr = ''
                        mask = '/24'
                    mac = str(cur_netplan_file['network']['ethernets'][aname]['macaddress'])
                    self.current_settings['DeviceIpAddr1'] = addr
                    self.current_settings['MacAddr1'] = mac
                    self.current_settings['DeviceIpMask1'] = mask
                    self.current_settings['DHCP1'] = bool(cur_netplan_file['network']['ethernets'][aname]['dhcp4'])
                    srv_mask1 = '/24'
                    if 'gateway4' in cur_netplan_file['network']['ethernets'][aname]:
                        gw = cur_netplan_file['network']['ethernets'][aname]['gateway4']
                    elif 'routes' in cur_netplan_file['network']['ethernets'][aname]:
                        gw = cur_netplan_file['network']['ethernets'][aname]['routes'][0]['via']
                        srv_mask1 = str(cur_netplan_file['network']['ethernets'][aname]['routes'][0]['to'])
                        if '0.0.0.0' in srv_mask1:
                            srv_mask1 = "/24"
                    else:
                        gw = ''
                    self.current_settings['DeviceIpGW1'] = gw
                    self.current_settings['ServersIpMask1'] = srv_mask1[srv_mask1.rfind("/"):]
                aname = 'eth1'
                if aname in cur_netplan_file['network']['ethernets']:
                    if 'addresses' in cur_netplan_file['network']['ethernets'][aname]:
                        addr = str(cur_netplan_file['network']['ethernets'][aname]['addresses'])
                        addr = addr[addr.find("'") + 1:]
                        mask = addr[addr.find("/"):addr.find("'")]
                        addr = addr[:addr.find('/')]
                    else:
                        addr = ''
                        mask = '/24'
                    mac = str(cur_netplan_file['network']['ethernets'][aname]['macaddress'])
                    self.current_settings['DeviceIpAddr2'] = addr
                    self.current_settings['MacAddr2'] = mac
                    self.current_settings['DeviceIpMask2'] = mask
                    self.current_settings['DHCP2'] = bool(cur_netplan_file['network']['ethernets'][aname]['dhcp4'])
                    srv_mask2 = '/24'
                    if 'gateway4' in cur_netplan_file['network']['ethernets'][aname]:
                        gw = cur_netplan_file['network']['ethernets'][aname]['gateway4']
                    elif 'routes' in cur_netplan_file['network']['ethernets'][aname]:
                        gw = cur_netplan_file['network']['ethernets'][aname]['routes'][0]['via']
                        srv_mask2 = str(cur_netplan_file['network']['ethernets'][aname]['routes'][0]['to'])
                        if '0.0.0.0' in srv_mask2:
                            srv_mask2 = "/24"
                    else:
                        gw = ''
                    self.current_settings['DeviceIpGW2'] = gw
                    self.current_settings['ServersIpMask2'] = srv_mask2[srv_mask2.rfind("/"):]
            path = '/usr/share/synapse/device/storage/'
            try:
                device_dir = self.send_command("ls /usr/share/synapse/device/storage", True).splitlines()
                filename = 'ConnectionInfo-ConnectionInfo0.json'
                if filename in device_dir:
                    cur_device_file = self.convert_from_json(self.send_command(f"cat {path}{filename}"))
                    self.current_settings['ServerIpAddrA1'] = self.get_from_dict(cur_device_file['value'], 'server_ip_addr', '')
                    self.current_settings['ServerIpAddrA2'] = self.get_from_dict(cur_device_file['value'], 'server_ip_addr2', '')
                    self.current_settings['ServerIpAddrB1'] = self.get_from_dict(cur_device_file['value'], 'server_b_ip_addr', '')
                    self.current_settings['ServerIpAddrB2'] = self.get_from_dict(cur_device_file['value'], 'server_b_ip_addr2',
                                                                       '')
                    self.current_settings['ServerJsonPortA'] = int(
                        self.get_from_dict(cur_device_file['value'], 'server_tcp_port', '15351'))
                    self.current_settings['ServerJsonPortB'] = int(
                        self.get_from_dict(cur_device_file['value'], 'server_b_tcp_port', '15351'))
                    self.current_settings['ServerSecureTCP'] = bool(
                        self.get_from_dict(cur_device_file['value'], 'server_secure_tcp', ''))
                filename = 'DeviceInfo-DeviceInfo.json'
                if filename in device_dir:
                    cur_device_file = self.convert_from_json(self.send_command(f"cat {path}{filename}"))
                    self.current_settings['DeviceID'] = self.get_from_dict(cur_device_file['value'], 'unique_unit_id', '')
                    self.current_settings['UartUL2'] = True if self.get_from_dict(cur_device_file['value'], 'uart_path',
                                                                        '') == '/dev/ttyUL2' else False
                filename = 'DeviceData-DeviceData0.json'
                if filename in device_dir:
                    cur_device_file = self.convert_from_json(self.send_command(f"cat {path}{filename}"))
                    self.current_settings['DectActiveControl'] = bool(
                        self.get_from_dict(cur_device_file['value'], 'dect_active_control', ''))
                filename = 'LocalAudioMetersData-LocalAudioMetersData.json'
                if filename in device_dir:
                    cur_device_file = self.convert_from_json(self.send_command(f"cat {path}{filename}"))
                    self.current_settings['AMEnabled'] = bool(self.get_from_dict(cur_device_file['value'], 'Enabled', ''))
                    self.current_settings['AMLevelOverflow'] = float(
                        self.get_from_dict(cur_device_file['value']['Config'], 'LevelOverflow', ''))
                    self.current_settings['AMNominalLevel'] = float(
                        self.get_from_dict(cur_device_file['value']['Config'], 'NominalLevel', ''))
                    self.current_settings['AMSilenceAudioThreshold'] = float(
                        self.get_from_dict(cur_device_file['value']['Config'], 'SilenceAudioThreshold', ''))
                    self.current_settings['AMSilenceCountThreshold'] = int(
                        self.get_from_dict(cur_device_file['value']['Config'], 'SilenceCountThreshold', ''))
            except Exception as exc:
                self.send_log_string(f"Something went wrong. {exc}")
            path = '/etc/chrony/chrony.conf'
            try:
                chrony_dir = self.send_command("ls /etc/chrony", True).splitlines()
                filename = 'chrony.conf'
                if filename in chrony_dir:
                    cur_device_file = self.send_command(f"cat {path}").split('\n')
                    self.current_settings['TimeServers'] = ','.join([i[7:] for i in cur_device_file if 'server' in i])
                else:
                    chrony_dir = self.send_command("ls /etc/systemd", True).splitlines()
                    filename = 'timesyncd.conf'
                    if filename in chrony_dir:
                        cur_device_file = self.send_command(f"cat /etc/systemd/timesyncd.conf").split('\n')
                        servers = []
                        for i in cur_device_file:
                            if 'NTP=' in i:
                                servers.extend(i[i.index('=') + 1:].strip().split(' '))
                        self.current_settings['TimeServers'] = ','.join(servers)
            except Exception as exc:
                self.send_log_string(f"Something went wrong. {exc}")
            self.current_settings['OsName'] = self.osname
            self.update_entry.emit(self.current_settings)
        except Exception as exc:
            self.send_log_string(f"Something went wrong. {exc}")
        else:
            self.send_log_string(f"Device settings received")

    def resource_path(self, relative_path):
        try:
            base_path = sys._MEIPASS
        except Exception:
            base_path = os.path.abspath(".")
        return os.path.join(base_path, relative_path)

    def check_sd_write(self):
        if self.check_connected():
            self.send_command('touch cardtest')
            if not 'cardtest' in self.send_command('ls').splitlines():
                return False
            else:
                self.send_command('rm cardtest')
                return True
        else:
            return False

    def check_and_repair_partition(self):
        if self.check_connected():
            cmd = "df -h | grep '/dev/root'"
            free_space = self.send_command(f'bash -c "{cmd}"', True).strip().split(' ')
            free = [i for i in free_space if i !=''][4]
            if '%' in free:
                free = free.replace('%','')
                if int(free) > 20:
                    cmd = f"bash -c 'rm /etc/.partition_extended /home/ubuntu/partition_extended'"
                    self.send_command(cmd, True)
                    cmd = f"bash -c 'mount -o remount,ro / ; e2fsck -f -y /dev/mmcblk0p2 ; mount -o remount,rw /'"
                    self.send_command(cmd, True)
                    cmd = f"bash -c 'growpart /dev/mmcblk0 2 -v -u off ; partx -u /dev/mmcblk0 ; resize2fs /dev/mmcblk0p2'"
                    self.send_command(cmd,True)
                    time.sleep(1)
                    cmd = "df -h | grep '/dev/root'"
                    free_space_new = self.send_command(f'bash -c "{cmd}"', True).strip().split(' ')
                    if free_space_new == free_space:
                        return False
                    else:
                        return True
                else:
                    return True
        else:
            return False

    def check_sysrq(self):
        if self.check_connected():
            if not 'sysrq-trigger' in self.send_command("ls /proc | grep sysrq-trigger").split('\n'):
                return False
            else:
                return True
        else:
            return False

    def backup_files_to_boot(self):
        makedirs = (f"mkdir -p /boot/uboot/settings/device && "
                    f"mkdir -p /boot/uboot/settings/dma-audio-driver && "
                    f"mkdir -p /boot/uboot/settings/etc && "
                    f"touch /boot/uboot/settings/{self.current_device_service}")
        self.send_command(f'bash -c "{makedirs}"', True)
        self.send_command(f"cp -r -f /usr/share/synapse/device/storage /boot/uboot/settings/device/storage", True)
        self.send_command(f"cp -r -f /usr/share/synapse/dma-audio-driver/storage /boot/uboot/settings/dma-audio-driver/storage", True)
        self.send_command(f"cp -r -f /usr/share/synapse/dma-audio-driver/licence* /boot/uboot/settings/dma-audio-driver", True)
        self.send_command(f"cp -r -f /etc/netplan/ /boot/uboot/settings/", True)
        self.send_command(f"cp -f /etc/hostname /boot/uboot/settings/etc/", True)
        self.send_command(f"cp -f /etc/hosts /boot/uboot/settings/etc/", True)
        self.send_command(f"cp -r -f /etc/chrony/ /boot/uboot/settings/", True)

    def get_hwinfo_file(self,**kwargs):
        folderpath = kwargs.get('folderpath','')
        if self.check_connected():
            try:
                cur_dir = "/usr/share/synapse/dma-audio-driver/"
                filename = 'licence.hw.info'
                if filename in self.send_command(f'ls {cur_dir}'):
                    self.connect_sftp()
                    self.receive_sftp(f'{cur_dir}/{filename}', folderpath)
                    self.close_sftp()
                else:
                    self.send_log_string(f'{filename} not found')
            except Exception as exc:
                self.send_log_string(f'{exc}.')
        else:
            self.send_log_string(f'Not connected')

    def send_license_file(self,**kwargs):
        filepath = kwargs.get('filepath','')
        head, tail = os.path.split(filepath)
        if self.check_connected():
            try:
                cur_dir = "/usr/share/synapse/dma-audio-driver/"
                self.connect_sftp()
                self.send_sftp(filepath)
                self.close_sftp()
                self.send_command(f'mv {tail} {cur_dir}', True)
            except Exception as exc:
                self.send_log_string(f'{exc}.')
        else:
            self.send_log_string(f'Not connected')

    def delete_license_file(self):
        if self.check_connected():
            if self.ask_user_dialog("Licenses deleting", "Delete all license files?"):
                try:
                    cur_dir = "/usr/share/synapse/dma-audio-driver/"
                    self.send_command(f'rm {cur_dir}licence*', True)
                    self.send_log_string(f'The license has been deleted.')
                except Exception as exc:
                    self.send_log_string(f'{exc}.')
        else:
            self.send_log_string(f'Not connected')

    def set_ptp_mode(self,**kwargs):
        new_mode = kwargs.get('mode',0)
        self.send_log_string('ptp mode is changing...')
        filename = '/etc/linuxptp/timemaster.conf'
        if 'timemaster.conf' in self.send_command('ls /etc/linuxptp/',True):
            cmd = f"sed -i 's/^#\+/#/' {filename}"
            self.send_command(f"bash -c '{self.convert_to_base64(cmd)}'",True)
            cmd = f"sed -i -E 's/^#(\[ptp_domain |interfaces |delay )/\\1/' {filename}"
            self.send_command(f"bash -c '{self.convert_to_base64(cmd)}'",True)
            if new_mode == 1:
                cmd = f"sed -i -E 's/^(\[ptp_domain |interfaces |delay )/#\\1/' {filename}"
                self.send_command(f"bash -c '{self.convert_to_base64(cmd)}'", True)
            self.send_command(f"systemctl restart timemaster", True)
            self.send_log_string('ptp mode changed.')
        else:
            self.send_log_string('no linuxptp found.')


    def set_timezone(self,**kwargs):
        new_timezone = kwargs.get('timezone','')
        self.send_log_string('Timezone is changing...')
        self.send_command(f'bash -c "timedatectl set-timezone {new_timezone}"',True)
        self.send_log_string(f"New date: {self.send_command('date').strip()}")
        self.send_log_string('Timezone changed.')

    def set_new_renderer(self,**kwargs):
        renderer = kwargs.get('renderer', 2)
        self.send_log_string('Renderer is changing...')
        netplans = self.send_command('ls /etc/netplan/').strip().splitlines()
        if renderer == 1:
            self.send_log_string('NetworkManager is enabling...')
            cmd1 = f"sed -i 's/renderer: networkd/renderer: NetworkManager/' /etc/netplan/*.yaml"
            cmd2 = f'systemctl disable systemd-networkd ; systemctl enable NetworkManager'
        else:
            self.send_log_string('networkd is enabling...')
            cmd1 = f"sed -i 's/renderer: NetworkManager/renderer: networkd/' /etc/netplan/*.yaml"
            cmd2 = f'systemctl disable NetworkManager ; systemctl enable systemd-networkd'
        self.send_command(f'bash -c "{cmd1} ; {cmd2}"', True)
        self.send_log_string('Renderer changed. Reboot is needed')

    def set_new_device_mode(self,**kwargs):
        mode = kwargs.get('mode', 1)
        self.send_log_string('Device mode is changing...')
        if self.synapse_device_status != 'not-found' and self.dma_driver_status != 'not-found':
            stopping_service = None
            starting_service = None
            if mode == 1:
                stopping_service = self.dma_driver
                starting_service = self.synapse
                self.send_log_string('Synapse is enabling. Please wait...')
            elif mode == 2:
                stopping_service = self.synapse
                starting_service = self.dma_driver
                self.send_log_string('AES67 is enabling. Please wait...')
            cmd1 = f'systemctl stop {stopping_service} ; systemctl disable {stopping_service} ; systemctl mask {stopping_service}'
            cmd2 = f'systemctl unmask {starting_service} ; systemctl enable {starting_service} ; systemctl restart {starting_service}'
            self.send_command(f'bash -c "{cmd1}"', True)
            self.send_command(f'bash -c "{cmd2}"', True)
            self.send_log_string('Device mode changed')

    def get_sha256(self, filepath) -> str:
        h = hashlib.sha256()
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        return h.hexdigest().lower()

    def update_firmware(self,**kwargs):
        filepath = kwargs.get('filepath', '')
        cleaninstall = kwargs.get('cleaninstall',False)
        autoreboot = ' ; reboot' if kwargs.get('autoreboot',False) else ''
        if filepath != '':
            if self.check_connected():
                self.connect_sftp()
                if self.check_sd_write() and self.check_and_repair_partition():
                    head, tail = os.path.split(filepath)
                    checksum_src = self.get_sha256(filepath)
                    if filepath[-4:] == '.deb':
                        if self.send_sftp(filepath):
                            tail = tail.replace(' ', '\ ')
                            tail = tail.replace('(', '\(')
                            tail = tail.replace(')', '\)')
                            self.send_log_string(f"Installing {tail}")
                            if 'aes67' in tail and cleaninstall:
                                change_address = f" ; sed -i -E 's/(\"Address\"\s*:\s*)\"[^\"]*\"/\\1\"0.0.0.0\"/' /usr/share/synapse/dma-audio-driver/storage/AppConfig-AppConfig.json ; systemctl restart synapse-dma-audio-driver"
                            else:
                                change_address = ''
                            cmd_clean = ''
                            if cleaninstall:
                                if 'aes67' in tail:
                                    dpkg_name = 'synapse-x-media-dma-aes67-audio-driver'
                                    folder = '/usr/share/synapse/dma-audio-driver'
                                else:
                                    dpkg_name = 'synapse-device'
                                    folder = '/usr/share/synapse/device'
                                cmd_clean = f'apt-get purge {dpkg_name} -y ; rm -r {folder} ; '
                            cmd = f'{cmd_clean}dpkg -i /home/ubuntu/{tail} ; rm /home/ubuntu/{tail}{change_address} ; sync'
                            self.send_command(f"sh -c \"nohup bash -c '{self.convert_to_base64(cmd)}' > /dev/null 2>&1{autoreboot}\"", True)
                            self.send_log_string("Installed")
                    elif filepath[-4:] == '.tar':
                        if self.send_sftp(filepath):
                            checksum_dst = self.send_command(f'sha256sum ./{tail}').split()[0]
                            if checksum_src == checksum_dst:
                                self.send_log_string("Checksum OK")
                                self.send_log_string('Installing boot')
                                self.send_command(
                                    f"bash -c 'rm /boot/uboot/* ; tar -C \"/boot/uboot\" -xvf ./{tail} ; rm ./{tail} ; sync'", True)
                                self.send_log_string('Done. Reboot is needed')
                            else:
                                self.send_log_string("Checksum problem")
                    elif filepath[-7:] == '.img.xz':
                        if self.check_sysrq():
                            self.send_log_string("Installing img")
                            if not cleaninstall:
                                self.backup_files_to_boot()
                            dir = '/tmp/ramdrive/'
                            self.send_command(f"mkdir {dir}", False)
                            self.send_command(f"mount -t tmpfs -o size=512M tmpfs {dir}", True)
                            time.sleep(0.5)
                            if self.send_sftp(filepath, dir):
                                self.send_log_string("Preparing...")
                                checksum_dst = self.send_command(f'sha256sum {dir}{tail}').split()[0]
                                if checksum_src == checksum_dst:
                                    self.send_log_string("Checksum OK")
                                    size = self.send_command(
                                        f"xz -l {dir}{tail} | grep '{tail}'").strip().split(' ')
                                    size = [i for i in size if i != '']
                                    max_value_str = str()
                                    for i in size:
                                        if i == 'MiB' and size[size.index(i) + 2] == 'MiB':
                                            max_value_str = size[size.index(i) + 1]
                                            max_value_str = max_value_str[0:max_value_str.index('.')]
                                            max_value_str = max_value_str.replace(',', '')
                                            break
                                    max_value : float
                                    if max_value_str != '' and max_value_str.isdigit():
                                        max_value = float(max_value_str) * 1024 * 1024
                                    else:
                                        max_value = 3000000000
                                    stop_command = f"systemctl stop synapse-device ; systemctl stop synapse-dma-audio-driver"
                                    ro_command = f"echo 1 > /proc/sys/kernel/sysrq ; sleep 1 ; echo u > /proc/sysrq-trigger ; sleep 1 ; mount -o remount,rw {dir}"
                                    disk = "mmcblk0"
                                    if 'p2.img.xz' in tail:
                                        disk = "mmcblk0p2"
                                    xz_command = f'xz -dc {dir}{tail} | dd of=/dev/{disk} bs=4M conv=fsync status=progress > {dir}log 2>&1'
                                    sysrq_command = 'echo b > /proc/sysrq-trigger'
                                    self.send_log_string("Image burning")
                                    self.send_command(
                                        f"sh -c \"nohup bash -c '{stop_command} ; {ro_command} ; {xz_command} ; sleep 10 ; {sysrq_command}' > /dev/null 2>&1 &\"",True)
                                    time.sleep(0.5)
                                    count,prev_cur_value = 0,0
                                    problem,cur_value_str = '',''
                                    while count < 10:
                                        try:
                                            log = self.send_command(f"cat {dir}log", True, None, 6).splitlines()
                                        except Exception as exc:
                                            count += 1
                                        else:
                                            if len(log) <= 4:
                                                count += 1
                                            elif len(log) > 4:
                                                log = log[-4:]
                                                cur_value_str = log[-1][0:log[-1].index(' ')]
                                                if cur_value_str != '' and cur_value_str.isdigit():
                                                    cur_value = float(cur_value_str)
                                                else:
                                                    cur_value = 0
                                                proc = f"{(cur_value * 100 // max_value):.0f}"
                                                self.send_log_string(f"Burning {proc}%",True)
                                                if 'records in' in log[1]:
                                                    if proc == "100":
                                                        self.send_log_string("Burning 100%",True)
                                                        break
                                                    else:
                                                        count = 10
                                                count = count + 1 if prev_cur_value == cur_value else 0
                                                prev_cur_value = cur_value
                                        time.sleep(3)
                                    if count > 9:
                                        self.send_log_string("Problem, auto-restart has been planned")
                                    else:
                                        self.send_command(f"sync", True)
                                        self.send_log_string("Rebooting...")
                                    self.add_task("EXIT")
                                else:
                                    self.send_log_string("Checksum problem")
                            else:
                                self.send_log_string('Problem downloading')
                        else:
                            self.send_log_string('No sysrq trigger')
                    elif filepath[-4:] == '.hex':
                        if self.send_sftp(self.resource_path('device_flasher_2.out')):
                            if self.send_sftp(filepath):
                                self.send_command(f"chmod +x ./device_flasher_2.out", True)
                                uart_path = '/dev/ttyUL2' if 'ttyUL2' in self.send_command(f"ls /dev/tty*", True) else '/dev/ttyPS1'
                                if 'TR804F' in tail:
                                    self.send_log_string('Update FP...')
                                    cmd = f"systemctl stop synapse-device ; systemctl stop synapse-dma-audio-driver ; ./device_flasher_2.out UART={uart_path} FRONT=./{tail}{autoreboot}"
                                    self.send_command(f"sh -c \"nohup bash -c '{cmd}'\"", True,None,300)
                                elif 'TR804DECT' in tail or 'TR807DECT' in tail:
                                    if 'TR804DECT' in tail:
                                        dev,cmd_type = '4','DECT'
                                    else:
                                        dev, cmd_type = '2', 'TR807'
                                    self.send_log_string('Update DECT...')
                                    cmd_cycle = 'for slot in {1..'+ dev + '}; do ' + f'./device_flasher_2.out UART={uart_path} ' + 'SLOT=\${slot} ' + f'{cmd_type}=./{tail} > /dev/null 2>&1 ; done'
                                    cmd = f'systemctl stop synapse-device ; systemctl stop synapse-dma-audio-driver ; {cmd_cycle} ; rm ./device_flasher_2.out ; rm ./{tail} ; sync{autoreboot}'
                                    try:
                                        self.send_command(f"sh -c \"nohup bash -c '{cmd}' > /dev/null 2>&1\"", True,None,300)
                                    except:
                                        ...
                        else:
                            self.send_log_string('No device_flasher_2.out found')
                    elif filepath[-4:] == '.bin':
                        if 'dect_bs_arm' in tail:
                            flasher_type = 'artery_flasher.updater'
                            erase_cmd = './artery_flasher.updater -p /dev/ttyPS1 -f A32F4 -e'
                            write_cmd = f'./artery_flasher.updater -p /dev/ttyPS1 -f A32F4 -v -V -w ./{tail}'
                            self.send_log_string('Update Artery...')
                        elif 'dect_fp_fpga' in tail:
                            flasher_type = 'fpga_flasher.updater'
                            erase_cmd = './fpga_flasher.updater -p /dev/ttyPS1 -s 115200 -e'
                            write_cmd = f'./fpga_flasher.updater -p /dev/ttyPS1 -s 115200 -f ./{tail}'
                            self.send_log_string('Update FPGA...')
                        else:
                            flasher_type,erase_cmd,write_cmd = '','',''
                            self.send_log_string('Wrong bin file')
                        if flasher_type != '':
                            if self.send_sftp(self.resource_path(flasher_type)):
                                self.send_command(f"chmod +x ./{flasher_type}", True)
                                if self.send_sftp(filepath):
                                    cmd = f'systemctl stop synapse-device ; systemctl stop synapse-dma-audio-driver ; {erase_cmd} ; {write_cmd} ; rm ./{flasher_type} ; rm ./{tail} ; sync{autoreboot}'
                                    try:
                                        self.send_log_string('Update started...')
                                        self.send_command(f"sh -c \"nohup bash -c '{cmd}' > {flasher_type}.log 2>&1\"", True,None,300)
                                        last_string = self.send_command(f"cat ./{flasher_type}.log").strip().splitlines()[-1]
                                        self.send_log_string(f'Updating finished...{last_string}')
                                        del last_string
                                    except:
                                        ...
                                    self.send_log_string('Done. Reboot is needed')
                    else:
                        self.send_log_string('No transmit')
                else:
                    self.send_log_string('Prt: BAD')
                self.close_sftp()
            else:
                self.send_log_string('Can not connect')

    def convert_to_base64(self, command: str) -> str:
        b64 = base64.b64encode(command.encode('utf-8')).decode('ascii')
        return f'echo {b64} | base64 -d | bash'

    def convert_from_yaml(self, data):
        return yaml.safe_load(data)

    def convert_to_yaml(self, data):
        return yaml.dump(data, indent=2, default_flow_style=False)

    def convert_from_json(self, data):
        return json.loads(data)

    def convert_to_json(self, data):
        return json.dumps(data, indent=4, ensure_ascii=False)

    def file_to_device(self,data, filename, dir):
        data = data.replace("`", "\\`")
        data = data.replace("$", "\\$")
        data = data.replace('"', '\\"').splitlines()
        data = '\n'.join(data)
        lst = self.send_command(f'ls', True)
        if filename in lst:
            self.send_command(f'rm {filename}', True)
        cmd_1 = f'echo -e "{data}" > {filename}'
        cmd_2 = f'chown --reference={dir}{filename} {filename}'
        cmd_3 = f'chmod --reference={dir}{filename} {filename}'
        cmd_4 = f'mv {filename} {dir}{filename}'
        full_cmd = f"bash -c '{cmd_1} ; {cmd_2} ; {cmd_3} ; {cmd_4}'"
        self.send_command(full_cmd,True)

    def ask_user_dialog(self,header,text):
        result_obj = DialogResult()
        # Блокируем поток и ждем ответа от главного интерфейса
        result_obj.mutex.lock()
        self.request_decision.emit(result_obj,header,text)
        # Фоновый поток засыпает, пока GUI не вызовет condition.wakeAll()
        result_obj.condition.wait(result_obj.mutex)
        # Читаем ответ, который записал GUI поток
        user_agreed = result_obj.value
        result_obj.mutex.unlock()
        return user_agreed

class SynapseDevice:
    def __init__(self):
        self.thread : QThread
        self.worker : InteractiveSSHWorker
        self.thread = None
        self.worker = None
        self.isTr804 = False
        self.update_filepath = ''
        self.all_timezones = {
            "UTC-12": "Etc/GMT+12",
            "UTC-11 Паго-Паго": "Pacific/Pago_Pago",
            "UTC-10 Гонолулу": "Pacific/Honolulu",
            "UTC-09 Анкоридж": "America/Anchorage",
            "UTC-08 Лос-Анджелес": "America/Los_Angeles",
            "UTC-07 Финикс": "America/Phoenix",
            "UTC-06 Чикаго": "America/Chicago",
            "UTC-05 Нью-Йорк": "America/New_York",
            "UTC-04 Сантьяго": "America/Halifax",
            "UTC-03 Буэнос-Айрес": "America/Argentina/Buenos_Aires",
            "UTC-02 Южная Георгия": "Atlantic/South_Georgia",
            "UTC-01 Азорские о-ва": "Atlantic/Azores",
            "UTC±00 Лондон(UTC/GMT)": "Atlantic/Reykjavik",
            "UTC+01 Берлин": "Europe/Berlin",
            "UTC+02 Калининград(МСК−1)": "Europe/Kaliningrad",
            "UTC+03 Москва(МСК)": "Europe/Moscow",
            "UTC+04 Самара(МСК+1)": "Europe/Samara",
            "UTC+05 Екатеринбург(МСК+2)": "Asia/Yekaterinburg",
            "UTC+06 Омск(МСК+3)": "Asia/Omsk",
            "UTC+07 Красноярск(МСК+4)": "Asia/Krasnoyarsk",
            "UTC+08 Иркутск(МСК+5)": "Asia/Irkutsk",
            "UTC+09 Якутск(МСК+6)": "Asia/Yakutsk",
            "UTC+10 Владивосток(МСК+7)": "Asia/Vladivostok",
            "UTC+11 Магадан(МСК+8)": "Asia/Magadan",
            "UTC+12 Петр-Камч(МСК+9)": "Asia/Kamchatka",
            "UTC+13 Самоа": "Pacific/Tongatapu",
            "UTC+14 Острова Лайн": "Pacific/Kiritimati"
        }

        self.init_ui()

    def init_ui(self):
        self.CentralWidget = central_widget

        self.MarginsContent = (1, 1, 1, 1)
        self.AllDisablableElements = []
        self.ValidateLineEdits = []

        main_layout = QVBoxLayout(self.CentralWidget)
        main_layout.setContentsMargins(*self.MarginsContent)
        main_layout.setSpacing(0)

        # ========================================== Frame Connection ==========================================
        self.connection_frame = QWidget()
        self.connection_frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout_connection_frame = QVBoxLayout(self.connection_frame)
        layout_connection_frame.setContentsMargins(*self.MarginsContent)
        self.connection_tabs = QTabWidget()
        # Tab1
        connection_tab_1 = QWidget()
        layout_connection_tab_1 = QGridLayout(connection_tab_1)
        # layout_connection_tab_1.setSpacing(0)
        layout_connection_tab_1.setContentsMargins(*self.MarginsContent)
        layout_connection_tab_1.setColumnStretch(0, 0)
        layout_connection_tab_1.setColumnStretch(1, 0)
        layout_connection_tab_1.setColumnStretch(2, 0)
        layout_connection_tab_1.setColumnStretch(3, 0)

        self.EntryDeviceIP = self.create_qlineedit(False,False,"192.168.88.137", 'Enter IP-address')

        self.ButtonConnect = QPushButton("Connect")
        self.ButtonConnect.setCheckable(True)
        self.ButtonConnect.clicked.connect(self.connect_ssh)
        # self.ButtonConnect.setMinimumWidth(100)
        self.CheckBoxJH = QCheckBox("Enable Jumphost")
        self.CheckBoxJH.setChecked(False)

        self.EntryDeviceIP.returnPressed.connect(self.ButtonConnect.click)

        layout_connection_tab_1.addWidget(QLabel('IP-address:'), 0, 0)
        layout_connection_tab_1.addWidget(self.EntryDeviceIP, 0, 1)
        layout_connection_tab_1.addWidget(self.CheckBoxJH, 0, 2)
        layout_connection_tab_1.addWidget(self.ButtonConnect, 1, 0, 1, 4)

        self.connection_tabs.addTab(connection_tab_1, "Connection")

        # Tab2
        connection_tab_2 = QWidget()
        layout_connection_tab_2 = QGridLayout(connection_tab_2)
        layout_connection_tab_2.setSpacing(2)
        layout_connection_tab_2.setContentsMargins(*self.MarginsContent)
        layout_connection_tab_2.setColumnStretch(0, 0)
        layout_connection_tab_2.setColumnStretch(1, 0)
        layout_connection_tab_2.setColumnStretch(2, 0)
        layout_connection_tab_2.setColumnStretch(3, 0)

        self.EntryDeviceUser = self.create_qlineedit(False,False,'ubuntu', 'Device username')
        self.EntryDevicePass = self.create_qlineedit(False,False,'temppwd', 'Device password', 60, True)
        self.EntryJHAddress = self.create_qlineedit(False,False,'192.168.88.10', 'JumpHost address')
        self.EntryJHPort = self.create_qlineedit(False,False,'22', 'JumpHost port')
        self.EntryJHPort.setValidator(QIntValidator(1, 65535))
        self.EntryJHUser = self.create_qlineedit(False,False,'synapse', 'JumpHost username')
        self.EntryJHPass = self.create_qlineedit(False,False,'synapse', 'JumpHost password', 60, True)

        current_row = 0

        layout_connection_tab_2.addWidget(QLabel('User:'), current_row, 0, Qt.AlignmentFlag.AlignRight)
        layout_connection_tab_2.addWidget(self.EntryDeviceUser, current_row, 1)
        layout_connection_tab_2.addWidget(QLabel('JH IP:'), current_row, 2, Qt.AlignmentFlag.AlignRight)
        layout_connection_tab_2.addWidget(self.EntryJHAddress, current_row, 3)
        layout_connection_tab_2.addWidget(QLabel('JH User:'), current_row, 4, Qt.AlignmentFlag.AlignRight)
        layout_connection_tab_2.addWidget(self.EntryJHUser, current_row, 5)

        current_row += 1

        layout_connection_tab_2.addWidget(QLabel('Password:'), current_row, 0, Qt.AlignmentFlag.AlignRight)
        layout_connection_tab_2.addWidget(self.EntryDevicePass, current_row, 1)
        layout_connection_tab_2.addWidget(QLabel('JH Port:'), current_row, 2, Qt.AlignmentFlag.AlignRight)
        layout_connection_tab_2.addWidget(self.EntryJHPort, current_row, 3)
        layout_connection_tab_2.addWidget(QLabel('JH Password:'), current_row, 4, Qt.AlignmentFlag.AlignRight)
        layout_connection_tab_2.addWidget(self.EntryJHPass, current_row, 5)

        self.connection_tabs.addTab(connection_tab_2, "Settings")
        layout_connection_frame.addWidget(self.connection_tabs)

        # ========================================== Frame Settings ==========================================
        self.settings_frame = QWidget()
        self.settings_frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout_settings_frame = QVBoxLayout(self.settings_frame)
        layout_settings_frame.setContentsMargins(0, 0, 0, 0)
        layout_settings_frame.setSpacing(0)
        # layout_settings_frame.setSpacing(0)
        layout_settings_frame.setContentsMargins(*self.MarginsContent)
        self.settings_tabs = QTabWidget()

        # Tab 1 - Parameters
        settings_tab_1 = QWidget()
        layout_settings_tab_1 = QGridLayout(settings_tab_1)
        layout_settings_tab_1.setContentsMargins(0, 0, 0, 0)
        layout_settings_tab_1.setSpacing(2)

        self.EntryDeviceIP1 = self.create_qlineedit(True,True,'192.168.88.137', 'IP-addr1 or set DHCP1')
        self.EntryDeviceIP2 = self.create_qlineedit(True,True,'192.168.188.137', 'IP-addr2 or set DHCP2')
        self.EntryDeviceMAC1 = self.create_qlineedit(True,True,'FA:CE:80:4A:00:00', 'Device MAC-address 1')
        self.EntryDeviceMAC2 = self.create_qlineedit(True,True,'FA:CE:80:4B:00:00', 'Device MAC-address 2')
        self.EntryDeviceMask1 = self.create_qlineedit(True,True,'255.255.255.0', 'xxx.xxx.xxx.xxx or xx')
        self.EntryDeviceMask2 = self.create_qlineedit(True,True,'255.255.255.0', 'xxx.xxx.xxx.xxx or xx')
        self.EntryDeviceID = self.create_qlineedit(True,True,'TR8040000', 'TR8040000')
        self.EntryDeviceID.setMaxLength(16)
        self.EntryServerAIP1 = self.create_qlineedit(True,True,'192.168.88.10', 'Server A IP-address 1')
        self.EntryServerAIP2 = self.create_qlineedit(True,True,'192.168.188.10', 'Server A IP-address 2')
        self.EntryServerBIP1 = self.create_qlineedit(True,True,'192.168.88.11', 'Server B IP-address 1')
        self.EntryServerBIP2 = self.create_qlineedit(True,True,'192.168.188.11', 'Server B IP-address 2')
        self.EntryServerMask1 = self.create_qlineedit(True,True,'255.255.255.0', 'xxx.xxx.xxx.xxx or xx')
        self.EntryServerMask2 = self.create_qlineedit(True,True,'255.255.255.0', 'xxx.xxx.xxx.xxx or xx')
        self.ButtonReadDevice = self.create_qpushbutton(True,"Read device")
        self.ButtonDefaultSettings = self.create_qpushbutton(True,"Default settings")
        self.ButtonFullUpdate1 = self.create_qpushbutton(True,"Update")

        self.ButtonFullUpdate1.clicked.connect(self.update_device)
        self.ButtonReadDevice.clicked.connect(self.read_device)
        self.ButtonDefaultSettings.clicked.connect(self.default_settings)
        self.EntryDeviceIP1.editingFinished.connect(lambda: self.ip_validation(self.EntryDeviceIP1))
        self.EntryDeviceIP2.editingFinished.connect(lambda: self.ip_validation(self.EntryDeviceIP2))
        self.EntryServerAIP1.editingFinished.connect(lambda: self.ip_validation(self.EntryServerAIP1))
        self.EntryServerAIP2.editingFinished.connect(lambda: self.ip_validation(self.EntryServerAIP2))
        self.EntryServerBIP1.editingFinished.connect(lambda: self.ip_validation(self.EntryServerBIP1))
        self.EntryServerBIP2.editingFinished.connect(lambda: self.ip_validation(self.EntryServerBIP2))
        self.EntryDeviceMask1.editingFinished.connect(lambda: self.mask_validation(self.EntryDeviceMask1))
        self.EntryDeviceMask2.editingFinished.connect(lambda: self.mask_validation(self.EntryDeviceMask2))
        self.EntryServerMask1.editingFinished.connect(lambda: self.mask_validation(self.EntryServerMask1))
        self.EntryServerMask2.editingFinished.connect(lambda: self.mask_validation(self.EntryServerMask2))
        self.EntryDeviceMAC1.editingFinished.connect(lambda: self.mac_validation(self.EntryDeviceMAC1))
        self.EntryDeviceMAC2.editingFinished.connect(lambda: self.mac_validation(self.EntryDeviceMAC2))

        current_row = 0

        layout_settings_tab_1.addWidget(QLabel('Device ID:'), current_row, 0, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_1.addWidget(self.EntryDeviceID, current_row, 1)
        layout_settings_tab_1.addWidget(self.ButtonReadDevice, current_row, 2, 1, 2)
        layout_settings_tab_1.addWidget(self.ButtonDefaultSettings, current_row, 4, 1, 2)

        current_row += 1

        layout_settings_tab_1.addWidget(QLabel('Device IP1:'), current_row, 0, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_1.addWidget(self.EntryDeviceIP1, current_row, 1)
        layout_settings_tab_1.addWidget(QLabel('Device Mask1:'), current_row, 2, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_1.addWidget(self.EntryDeviceMask1, current_row, 3)
        layout_settings_tab_1.addWidget(QLabel('Device MAC1:'), current_row, 4, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_1.addWidget(self.EntryDeviceMAC1, current_row, 5)

        current_row += 1

        layout_settings_tab_1.addWidget(QLabel('Device IP2:'), current_row, 0, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_1.addWidget(self.EntryDeviceIP2, current_row, 1)
        layout_settings_tab_1.addWidget(QLabel('Device Mask2:'), current_row, 2, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_1.addWidget(self.EntryDeviceMask2, current_row, 3)
        layout_settings_tab_1.addWidget(QLabel('Device MAC2:'), current_row, 4, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_1.addWidget(self.EntryDeviceMAC2, current_row, 5)

        current_row += 1

        layout_settings_tab_1.addWidget(QLabel('ServerA IP1:'), current_row, 0, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_1.addWidget(self.EntryServerAIP1, current_row, 1)
        layout_settings_tab_1.addWidget(QLabel('ServerB IP1:'), current_row, 2, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_1.addWidget(self.EntryServerBIP1, current_row, 3)
        layout_settings_tab_1.addWidget(QLabel('SrvMask IP1:'), current_row, 4, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_1.addWidget(self.EntryServerMask1, current_row, 5)

        current_row += 1

        layout_settings_tab_1.addWidget(QLabel('ServerA IP2:'), current_row, 0, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_1.addWidget(self.EntryServerAIP2, current_row, 1)
        layout_settings_tab_1.addWidget(QLabel('ServerB IP2:'), current_row, 2, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_1.addWidget(self.EntryServerBIP2, current_row, 3)
        layout_settings_tab_1.addWidget(QLabel('SrvMask IP2:'), current_row, 4, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_1.addWidget(self.EntryServerMask2, current_row, 5)

        current_row += 1

        layout_settings_tab_1.addWidget(self.ButtonFullUpdate1,current_row,0,1,6)

        self.settings_tabs.addTab(settings_tab_1, "Main")
        layout_settings_frame.addWidget(self.settings_tabs)

        # Tab 2 - Additional
        settings_tab_2 = QWidget()
        layout_settings_tab_2 = QGridLayout(settings_tab_2)
        layout_settings_tab_2.setContentsMargins(0, 0, 0, 2)
        layout_settings_tab_2.setSpacing(2)
        for i in (1,3,5):
            layout_settings_tab_2.setColumnStretch(i, 1)

        self.EntryDeviceGW1 = self.create_qlineedit(True,True,'', 'Gateway 1 IP-address')
        self.EntryDeviceGW2 = self.create_qlineedit(True,True,'', 'Gateway 2 IP-address')
        self.EntryServerAPort = self.create_qlineedit(True,True,'15351', 'Server A port')
        self.EntryServerBPort = self.create_qlineedit(True,True,'15351', 'Server B port')
        self.CheckBoxDHCP1 = self.create_qcheckbox(True,'LAN1')
        self.CheckBoxDHCP2 = self.create_qcheckbox(True,'LAN2')
        self.CheckBoxGateWay4 = self.create_qcheckbox(True)
        self.CheckBoxSecureTCP = self.create_qcheckbox(True)
        self.CheckBoxTimeServers = self.create_qcheckbox(True,'Timeservers:')
        self.CheckBoxSilenceDetector = self.create_qcheckbox(True)
        self.CheckBoxUseUL2 = self.create_qcheckbox(True)
        self.CheckBoxDectOff = self.create_qcheckbox(True)
        self.SpinBoxSilenceDetector = self.create_qdoublespinbox(True,-90.0,0.0,0.1)
        self.EntrySilenceTime = self.create_qlineedit(False,True,'3000', 'Detection time, ms')
        self.EntrySilenceTime.setValidator(QIntValidator(0, 300000))
        self.EntryTimeServers = self.create_qlineedit(False,False,'', 'xxx.xxx.xxx.xxx,yyy.yyy.yyy.yyy')
        self.EntryTimeServers.setEnabled(False)
        self.ButtonFullUpdate2 = self.create_qpushbutton(True,"Update")

        self.ButtonFullUpdate2.clicked.connect(self.update_device)
        self.CheckBoxDHCP1.toggled.connect(lambda: self.EntryDeviceIP1.editingFinished.emit())
        self.CheckBoxDHCP2.toggled.connect(lambda: self.EntryDeviceIP2.editingFinished.emit())
        self.CheckBoxTimeServers.toggled.connect(self.EntryTimeServers.setEnabled)
        self.EntryServerAPort.editingFinished.connect(lambda: self.port_validation(self.EntryServerAPort))
        self.EntryServerBPort.editingFinished.connect(lambda: self.port_validation(self.EntryServerBPort))
        self.EntryDeviceGW1.editingFinished.connect(lambda: self.ip_validation(self.EntryDeviceGW1))
        self.EntryDeviceGW2.editingFinished.connect(lambda: self.ip_validation(self.EntryDeviceGW2))

        current_row = 0
        layout_settings_tab_2.setRowStretch(0, 1)
        current_row +=1

        layout_settings_tab_2.addWidget(QLabel('ServerA port:'), current_row, 0, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_2.addWidget(self.EntryServerAPort, current_row, 1)
        layout_settings_tab_2.addWidget(QLabel('Secure TCP:'), current_row, 2, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_2.addWidget(self.CheckBoxSecureTCP, current_row, 3, Qt.AlignmentFlag.AlignCenter)
        layout_settings_tab_2.addWidget(QLabel('DHCP:'), current_row, 4, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_2.addWidget(self.CheckBoxDHCP1, current_row, 5, Qt.AlignmentFlag.AlignLeft)
        layout_settings_tab_2.addWidget(self.CheckBoxDHCP2, current_row, 5, Qt.AlignmentFlag.AlignRight)

        current_row += 1

        layout_settings_tab_2.addWidget(QLabel('ServerB port:'), current_row, 0, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_2.addWidget(self.EntryServerBPort, current_row, 1)
        layout_settings_tab_2.addWidget(QLabel('Use ttyUL2:'), current_row, 2, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_2.addWidget(self.CheckBoxUseUL2, current_row, 3, Qt.AlignmentFlag.AlignCenter)
        layout_settings_tab_2.addWidget(QLabel('Silence detector:'), current_row, 4, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_2.addWidget(self.CheckBoxSilenceDetector, current_row, 5, Qt.AlignmentFlag.AlignCenter)

        current_row += 1

        layout_settings_tab_2.addWidget(QLabel('Gateway IP1:'), current_row, 0, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_2.addWidget(self.EntryDeviceGW1, current_row, 1)
        layout_settings_tab_2.addWidget(QLabel('Auto DECT off:'), current_row, 2, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_2.addWidget(self.CheckBoxDectOff, current_row, 3, Qt.AlignmentFlag.AlignCenter)
        layout_settings_tab_2.addWidget(QLabel('Silence level, dB:'), current_row, 4, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_2.addWidget(self.SpinBoxSilenceDetector, current_row, 5)

        current_row += 1

        layout_settings_tab_2.addWidget(QLabel('Gateway IP2:'), current_row, 0, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_2.addWidget(self.EntryDeviceGW2, current_row, 1)
        layout_settings_tab_2.addWidget(QLabel('Gateway4:'), current_row, 2, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_2.addWidget(self.CheckBoxGateWay4, current_row, 3, Qt.AlignmentFlag.AlignCenter)
        layout_settings_tab_2.addWidget(QLabel('Silence time, ms:'), current_row, 4, Qt.AlignmentFlag.AlignRight)
        layout_settings_tab_2.addWidget(self.EntrySilenceTime, current_row, 5)

        current_row += 1

        layout_settings_tab_2.addWidget(self.CheckBoxTimeServers, current_row, 0)
        layout_settings_tab_2.addWidget(self.EntryTimeServers, current_row, 1, 1, 5)

        current_row += 1

        layout_settings_tab_2.addWidget(self.ButtonFullUpdate2, current_row, 0, 1, 6)

        self.settings_tabs.addTab(settings_tab_2, "Additional")

        # Tab 3 - controls
        controls_tab_3 = QTabWidget()
        layout_controls_tab_3 = QGridLayout(controls_tab_3)
        layout_controls_tab_3.setContentsMargins(*self.MarginsContent)
        layout_controls_tab_3.setSpacing(2)

        self.ButtonRestart = self.create_qpushbutton(True,'Restart service')
        self.ButtonStop = self.create_qpushbutton(True,'Stop service')
        self.ButtonStatus = self.create_qpushbutton(True,'Status service')
        self.ButtonReboot = self.create_qpushbutton(True,'Reboot device')
        self.ButtonRepairPartition = self.create_qpushbutton(True,'Repair partition')
        self.ButtonSetDeviceMode = self.create_qpushbutton(True,'Set device mode')
        self.ButtonSetRenderer = self.create_qpushbutton(True,'Set renderer')
        self.ButtonSetPTPMode= self.create_qpushbutton(True, 'Set ptp mode')
        self.ComboBoxUsePtpToSystem = self.create_qcombobox(True,['PTP to systime','no PTP to systime'],False)
        self.ComboBoxTimeZone = self.create_qcombobox(True,list(self.all_timezones.keys()),False,self.all_timezones.values())
        self.ComboBoxRenderer = self.create_qcombobox(True,['','NetworkManager','networkd'],False)
        self.ComboBoxRenderer.model().item(0).setEnabled(False)
        self.ComboBoxDeviceMode = self.create_qcombobox(True,['','Synapse device','AES67 Node'],False)
        self.ComboBoxDeviceMode.model().item(0).setEnabled(False)
        self.ButtonSendLicense = self.create_qpushbutton(True, 'Send license')
        self.ButtonGetLicense = self.create_qpushbutton(True, 'Get hw.info')
        self.ButtonDeleteLicenses = self.create_qpushbutton(True, 'Delete licenses')
        self.ButtonSetTimeZone = self.create_qpushbutton(True,'Set timezone')

        self.ButtonRestart.clicked.connect(lambda: self.send_command('restart_service'))
        self.ButtonStop.clicked.connect(lambda: self.send_command('stop_service'))
        self.ButtonStatus.clicked.connect(lambda: self.send_command('status_service'))
        self.ButtonReboot.clicked.connect(lambda: self.send_command('reboot_device'))
        self.ButtonRepairPartition.clicked.connect(lambda: self.send_command('repair_partition'))
        self.ButtonSetDeviceMode.clicked.connect(self.set_device_mode)
        self.ButtonSetRenderer.clicked.connect(self.set_renderer)
        self.ButtonSendLicense.clicked.connect(self.send_license_file)
        self.ButtonGetLicense.clicked.connect(self.get_license_file)
        self.ButtonDeleteLicenses.clicked.connect(self.delete_license_files)
        self.ButtonSetTimeZone.clicked.connect(self.set_timezone)
        self.ButtonSetPTPMode.clicked.connect(self.set_ptp_mode)

        current_row = 0

        layout_controls_tab_3.addWidget(self.ComboBoxTimeZone, current_row, 0)
        layout_controls_tab_3.addWidget(self.ButtonSetTimeZone, current_row, 1)
        layout_controls_tab_3.addWidget(QLabel(''), current_row, 2, Qt.AlignmentFlag.AlignRight)
        layout_controls_tab_3.addWidget(self.ButtonRepairPartition, current_row, 4)
        layout_controls_tab_3.addWidget(self.ButtonReboot, current_row, 5)

        current_row += 1

        layout_controls_tab_3.addWidget(self.ComboBoxRenderer, current_row, 0)
        layout_controls_tab_3.addWidget(self.ButtonSetRenderer, current_row, 1)
        layout_controls_tab_3.addWidget(self.ButtonSendLicense, current_row, 3)
        layout_controls_tab_3.addWidget(self.ButtonGetLicense, current_row, 4)
        layout_controls_tab_3.addWidget(self.ButtonDeleteLicenses, current_row, 5)

        current_row += 1

        layout_controls_tab_3.addWidget(self.ComboBoxDeviceMode,current_row,0)
        layout_controls_tab_3.addWidget(self.ButtonSetDeviceMode, current_row, 1)
        layout_controls_tab_3.addWidget(self.ButtonRestart, current_row, 3)
        layout_controls_tab_3.addWidget(self.ButtonStop, current_row, 4)
        layout_controls_tab_3.addWidget(self.ButtonStatus, current_row, 5)

        current_row += 1

        layout_controls_tab_3.addWidget(self.ComboBoxUsePtpToSystem,current_row,0)
        layout_controls_tab_3.addWidget(self.ButtonSetPTPMode, current_row, 1)

        self.settings_tabs.addTab(controls_tab_3, "Controls")

        # Tab 4 - firmware
        controls_tab_4 = QTabWidget()
        layout_controls_tab_4 = QGridLayout(controls_tab_4)
        layout_controls_tab_4.setContentsMargins(*self.MarginsContent)
        layout_controls_tab_4.setSpacing(2)

        self.LabelOSName = QLabel("")
        self.LabelFileName = QLabel("Filename:")
        self.ButtonOpenFile = self.create_qpushbutton(True,'Open file')
        self.ButtonInstall = self.create_qpushbutton(True,'Install')
        self.CheckBoxCleanInstall = self.create_qcheckbox(True,"Clean install")
        self.CheckBoxAutoReboot = self.create_qcheckbox(True, "Auto reboot",True)

        self.ButtonOpenFile.clicked.connect(self.open_file)
        self.ButtonInstall.clicked.connect(self.update_firmware)

        current_row = 0

        layout_controls_tab_4.addWidget(self.LabelOSName, current_row, 0, 1, 6, Qt.AlignmentFlag.AlignLeft)

        current_row += 1

        layout_controls_tab_4.addWidget(self.LabelFileName, current_row, 0, 1, 6,Qt.AlignmentFlag.AlignLeft)

        current_row += 1

        layout_controls_tab_4.addWidget(self.CheckBoxCleanInstall,current_row,0,1,2,Qt.AlignmentFlag.AlignLeft)
        layout_controls_tab_4.addWidget(self.CheckBoxAutoReboot, current_row, 2, 1, 2, Qt.AlignmentFlag.AlignLeft)

        current_row += 1

        layout_controls_tab_4.addWidget(self.ButtonOpenFile, current_row, 0,1,2)
        layout_controls_tab_4.addWidget(self.ButtonInstall, current_row, 2, 1, 2)

        self.settings_tabs.addTab(controls_tab_4, "Firmware")

        # ========================================== Frame Log ==========================================
        self.log_frame = QWidget()
        layout_log_frame = QVBoxLayout(self.log_frame)
        # layout_log_frame.setSpacing(0)
        layout_log_frame.setContentsMargins(*self.MarginsContent)
        self.TxtArea = QTextEdit()
        self.TxtArea.setReadOnly(True)
        self.TxtArea.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        layout_log_frame.addWidget(self.TxtArea)

        main_layout.addWidget(self.connection_frame, 1)
        main_layout.addWidget(self.settings_frame, 1)
        main_layout.addWidget(self.log_frame, 1)

        self.change_elements_state(False)

    def open_file(self):
        '''if self.isTr804:
            boot_filter = 'TR804BOOT*.tar'
            hex_filter = 'TR804*.hex'
            img_filter = 'TR804*p2.img.xz'
        else:
            boot_filter = 'TR807BOOT*.tar'
            hex_filter = 'TR807*.hex'
            img_filter = 'TR807*p2.img.xz'''
        boot_filter = 'TR80*BOOT*.tar'
        hex_filter = 'TR80*.hex'
        img_filter = 'TR80*p2.img.xz'
        filters = f"(synapse-device*.deb synapse-x-media-dma*.deb dect_bs_arm*.bin dect_fp_fpga*.bin {hex_filter} {boot_filter} {img_filter})"
        self.update_filepath = self.select_file(self.CentralWidget,"Open file","",filters)
        if self.update_filepath:
            self.LabelFileName.setText(f"Filename: {os.path.basename(self.update_filepath)}")
        else:
            self.LabelFileName.setText("Filename:")

    def send_command(self,command):
        if self.thread is not None:
            if self.worker is not None:
                self.worker.add_task('check_enabled_device')
                self.worker.add_task(command)
        else:
            self.update_txt_area('Not connected')

    def default_settings(self):
        if self.thread is not None:
            if self.worker is not None:
                self.dict_to_entry(self.worker.default_settings)
        else:
            self.update_txt_area('Not connected')

    def set_renderer(self):
        if self.thread is not None:
            if self.worker is not None:
                self.worker.add_task('set_renderer',renderer=self.ComboBoxRenderer.currentIndex())
        else:
            self.update_txt_area('Not connected')

    def send_license_file(self):
        if self.thread is not None:
            if self.worker is not None:
                filters = 'licence.info licence.key'
                filepath = self.select_file(self.CentralWidget, "Open license file", "", filters)
                if filepath != '':
                    self.worker.add_task('send_license',filepath=filepath)
        else:
            self.update_txt_area('Not connected')

    def get_license_file(self):
        if self.thread is not None:
            if self.worker is not None:
                folderpath = self.select_folder(self.CentralWidget, "Куда сохранить файл?")
                if folderpath != '':
                    folderpath+='/'
                    self.worker.add_task('get_license',folderpath=folderpath)
        else:
            self.update_txt_area('Not connected')

    def delete_license_files(self):
        if self.thread is not None:
            if self.worker is not None:
                self.worker.add_task('delete_license')
        else:
            self.update_txt_area('Not connected')

    def set_ptp_mode(self):
        if self.thread is not None:
            if self.worker is not None:
                self.worker.add_task('set_ptp_mode', mode=self.ComboBoxUsePtpToSystem.currentIndex())
        else:
            self.update_txt_area('Not connected')

    def set_timezone(self):
        if self.thread is not None:
            if self.worker is not None:
                self.worker.add_task('set_timezone',timezone=list(self.all_timezones.values())[self.ComboBoxTimeZone.currentIndex()])
        else:
            self.update_txt_area('Not connected')

    def set_device_mode(self):
        if self.thread is not None:
            if self.worker is not None:
                self.worker.add_task('set_device_mode',mode=self.ComboBoxDeviceMode.currentIndex())
        else:
            self.update_txt_area('Not connected')

    def update_firmware(self):
        if self.thread is not None:
            if self.worker is not None:
                self.worker.add_task('update_start')
                self.worker.add_task('update_firmware',
                                     filepath=self.update_filepath,
                                     cleaninstall=self.CheckBoxCleanInstall.isChecked(),
                                     autoreboot=self.CheckBoxAutoReboot.isChecked())
                self.worker.add_task('update_finish')
        else:
            self.update_txt_area('Not connected')

    def update_device(self):
        if self.thread is not None:
            if self.worker is not None:
                self.entry_to_dict(self.worker.main_settings)
                self.worker.add_task('update_start')
                self.worker.add_task('update_netplan')
                self.worker.add_task('update_chrony')
                self.worker.add_task('update_device_config')
                self.worker.add_task('update_finish')
        else:
            self.update_txt_area('Not connected')

    def read_device(self):
        if self.thread is not None:
            if self.worker is not None:
                self.worker.add_task("read_settings")
        else:
            self.update_txt_area('Not connected')

    def connect_ssh(self):
        if self.thread is None:
            self.thread = QThread()
            self.worker = InteractiveSSHWorker(self.EntryDeviceIP.text(),22,self.CheckBoxJH.isChecked(),
                                               self.EntryJHAddress.text(),self.EntryJHPort.text(),self.EntryJHUser.text(),
                                               self.EntryJHPass.text(),self.EntryDeviceUser.text(),self.EntryDevicePass.text())
            self.worker.moveToThread(self.thread)

            self.thread.started.connect(self.worker.run_loop)
            self.worker.log_signal.connect(self.update_txt_area)
            self.worker.buttons_state_signal.connect(self.update_buttons_state)
            self.worker.request_decision.connect(self.show_confirmation_dialog)
            self.worker.update_entry.connect(self.dict_to_entry)
            self.worker.device_status_signal.connect(self.update_device_mode)
            self.worker.renderer_status_signal.connect(self.update_renderer)
            self.worker.timezone_status_signal.connect(self.update_timezone)
            self.worker.ptp_status_signal.connect(self.update_ptp_status)

            self.worker.finished_signal.connect(self.thread.quit)
            self.thread.finished.connect(self.on_disconnected)
            self.thread.finished.connect(self.thread.deleteLater)

            self.thread.start()
        else:
            self.worker.add_task('EXIT')

    def on_disconnected(self):
        self.worker = None
        self.thread = None

    def mac_validation(self,line_edit : QLineEdit):
        is_error = False
        mask = '0123456789ABCDEF:'
        address = line_edit.text().upper()
        address = address.replace(';', ':')
        lst_mac = [i for i in address if i in mask]
        address = ''.join(lst_mac)
        new_mac = address
        if address == "":
            is_error = True
        else:
            lst_mac = [i for i in address.split(':') if i != '']
            if len(lst_mac) != 6:
                is_error = True
            for i in lst_mac:
                if int(i, 16) not in range(0, 256):
                    is_error = True
            new_mac = ':'.join([format(int(i, 16), '02X') for i in lst_mac])
        line_edit.setProperty("error", is_error)
        line_edit.setText(new_mac)
        self.update_entry_background(line_edit)

    def ip_validation(self, line_edit : QLineEdit):
        is_error = False
        mask = '0123456789.'
        address = line_edit.text()
        address = address.replace(',', '.')
        lst = [i for i in address if i in mask]
        address = ''.join(lst)
        new_ip = address
        if address != "":
            parts = [i for i in address.split('.') if i != '']
            if len(parts) != 4:
                is_error = True
            else:
                if any(not (0 <= int(p) < 255) for p in parts):
                    is_error = True
                new_ip = '.'.join(map(str, parts))
        else:
            is_dhcp_1 = (line_edit is self.EntryDeviceIP1 and self.CheckBoxDHCP1.isChecked())
            is_dhcp_2 = (line_edit is self.EntryDeviceIP2 and self.CheckBoxDHCP2.isChecked())
            is_gw1 = line_edit is self.EntryDeviceGW1
            is_gw2 = line_edit is self.EntryDeviceGW2
            is_srv = line_edit in (self.EntryServerAIP1,self.EntryServerAIP2,self.EntryServerBIP1,self.EntryServerBIP2)
            if not (is_dhcp_1 or is_dhcp_2 or is_gw1 or is_gw2 or is_srv):
                is_error = True
        line_edit.setProperty("error", is_error)
        line_edit.setText(new_ip)
        self.update_entry_background(line_edit)

    def mask_validation(self, line_edit : QLineEdit):
        is_error = False
        mask = '0123456789.'
        mask2 = '0123456789'
        address = line_edit.text()
        address = address.replace(',', '.')
        if len(address) < 3:
            parts = [i for i in address if i in mask2]
        else:
            parts = [i for i in address if i in mask]
        address = ''.join(parts)
        if address == "":
            address = "24"
        if len(address) < 3:
            cidr = int(address)
            if 0 <= cidr <= 32:
                binary_str = '1' * cidr + '0' * (32 - cidr)
                parts = [str(int(binary_str[i:i + 8], 2)) for i in range(0, 32, 8)]
                address = '.'.join(parts)
            else:
                is_error = True
        parts = [p for p in address.split('.') if p != '']
        if len(parts) != 4:
            is_error = True
        else:
            if any(not (0 <= int(p) <= 255) for p in parts):
                is_error = True
            else:
                binary_mask = ''.join(format(int(p), '08b') for p in parts)
                if '01' in binary_mask:
                    is_error = True
        line_edit.setProperty("error", is_error)
        new_mask = '.'.join(map(str, parts))
        line_edit.setText(new_mask)
        self.update_entry_background(line_edit)

    def port_validation(self, line_edit : QLineEdit):
        is_error = False
        mask = '0123456789'
        port = line_edit.text()
        lst = [i for i in port if i in mask]
        port = ''.join(lst)
        if port == '':
            port = '22'
        if not (0 < int(port) <= 65535):
            is_error = True
        line_edit.setProperty("error", is_error)
        line_edit.setText(port)
        self.update_entry_background(line_edit)

    def devid_validation(self, line_edit : QLineEdit):
        is_error = False
        devid = line_edit.text()
        devid = devid[:16]
        line_edit.setProperty("error", is_error)
        line_edit.setText(devid)
        self.update_entry_background(line_edit)

    def update_entry_background(self,line_edit : QLineEdit):
        palette = line_edit.palette()
        if line_edit.property("error"):
            palette.setColor(QPalette.ColorGroup.Normal, QPalette.ColorRole.Base, QColor("#ff8080"))
        else:
            palette.setColor(QPalette.ColorGroup.Normal, QPalette.ColorRole.Base, QColor("white"))
        line_edit.setPalette(palette)
        if any(e.property("error") for e in self.ValidateLineEdits):
            self.update_buttons_state('lock_update')
        else:
            self.update_buttons_state('unlock_update')

    def update_ptp_status(self,status):
        self.ComboBoxUsePtpToSystem.setCurrentIndex(status)

    def update_timezone(self,timezone):
        index = self.ComboBoxTimeZone.findText(timezone, Qt.MatchFlag.MatchContains)
        if index >= 0:
            self.ComboBoxTimeZone.setCurrentIndex(index)

    def update_renderer(self,renderer):
        self.ComboBoxRenderer.setCurrentIndex(renderer)

    def update_device_mode(self,synapse_state,dma_state):
        syn_st,dma_st = True,True
        if 'not-found' in synapse_state:
            syn_st = False
        if 'not-found' in dma_state:
            dma_st = False
        self.ComboBoxDeviceMode.model().item(1).setEnabled(syn_st)
        self.ComboBoxDeviceMode.model().item(2).setEnabled(dma_st)
        has_active = False
        for i in range(1, self.ComboBoxDeviceMode.count()):
            if self.ComboBoxDeviceMode.model().item(i).isEnabled():
                has_active = True
                self.ComboBoxDeviceMode.model().item(0).setEnabled(False)
                self.ComboBoxDeviceMode.model().item(0).setText('')
        if not has_active:
            self.ComboBoxDeviceMode.model().item(0).setEnabled(True)
            self.ComboBoxDeviceMode.model().item(0).setText('Not installed')
            self.ComboBoxDeviceMode.setCurrentIndex(0)
        if synapse_state == 'enabled':
            self.ComboBoxDeviceMode.setCurrentIndex(1)
        elif dma_state == 'enabled':
            self.ComboBoxDeviceMode.setCurrentIndex(2)

    def update_buttons_state(self,state):
        if state == 'connecting':
            self.ButtonConnect.setChecked(True)
            self.ButtonConnect.setText('Connecting...')
            self.change_elements_state(False)
        elif state == 'connected':
            self.ButtonConnect.setChecked(True)
            self.ButtonConnect.setText('Disconnect')
            self.change_elements_state(True)
        elif state == 'disconnected':
            self.ButtonConnect.setChecked(False)
            self.ButtonConnect.setText('Connect')
            self.change_elements_state(False)
        elif state == 'lock_update':
            self.ButtonFullUpdate1.setEnabled(False)
            self.ButtonFullUpdate2.setEnabled(False)
        elif state == 'unlock_update':
            self.ButtonFullUpdate1.setEnabled(True)
            self.ButtonFullUpdate2.setEnabled(True)

    def change_elements_state(self,new_state : bool):
        for i in self.AllDisablableElements:
            i.setEnabled(new_state)

    def select_folder(self,parent,title="Выберите папку",start_dir=''):
        folder_path = QFileDialog.getExistingDirectory(parent,title,start_dir)
        return folder_path

    def select_file(self, parent, title="Выберите файл", start_dir="", filters="Все файлы (*)"):
        file_path, _ = QFileDialog.getOpenFileName(parent, title, start_dir, filters)
        return file_path

    def show_confirmation_dialog(self, result_obj: DialogResult,header: str, text: str):
        # Создаем QMessageBox по правилам PyQt6
        msg_box = QMessageBox(self.CentralWidget)
        msg_box.setWindowTitle(header)
        msg_box.setText(text)

        # В PyQt6 используется QMessageBox.StandardButton
        yes_button = msg_box.addButton(QMessageBox.StandardButton.Yes)
        no_button = msg_box.addButton(QMessageBox.StandardButton.No)
        msg_box.setDefaultButton(QMessageBox.StandardButton.No)

        # Таймер на 30 секунд для автозакрытия окна
        timer = QTimer(msg_box)
        timer.setSingleShot(True)
        timer.timeout.connect(msg_box.close)
        timer.start(30000)  # 30 000 миллисекунд

        # exec() в PyQt6 пишется БЕЗ нижнего подчеркивания (в отличие от PyQt5)
        msg_box.exec()
        timer.stop()

        user_choice = msg_box.clickedButton() == yes_button

        # Безопасно передаем результат обратно в Worker и будим его
        result_obj.mutex.lock()
        result_obj.value = user_choice
        result_obj.condition.wakeAll()
        result_obj.mutex.unlock()

    def update_qlineedit(self,line_edit: QLineEdit,text=None):
        if text is not None:
            line_edit.setText(str(text))
        line_edit.editingFinished.emit()

    def entry_to_dict(self,dictionary):
        dictionary['DeviceIpAddr1'] = self.EntryDeviceIP1.text()
        dictionary['DeviceIpAddr2'] = self.EntryDeviceIP2.text()
        dictionary['MacAddr1'] = self.EntryDeviceMAC1.text()
        dictionary['MacAddr2'] = self.EntryDeviceMAC2.text()
        dictionary['DeviceIpMask1'] = self.EntryDeviceMask1.text()
        dictionary['DeviceIpMask2'] = self.EntryDeviceMask1.text()
        dictionary['ServerIpAddrA1'] = self.EntryServerAIP1.text()
        dictionary['ServerIpAddrA2'] = self.EntryServerAIP2.text()
        dictionary['ServerIpAddrB1'] = self.EntryServerBIP1.text()
        dictionary['ServerIpAddrB2'] = self.EntryServerBIP2.text()
        dictionary['ServersIpMask1'] = self.EntryServerMask1.text()
        dictionary['ServersIpMask2'] = self.EntryServerMask2.text()
        dictionary['ServerJsonPortA'] = int(self.EntryServerAPort.text())
        dictionary['ServerJsonPortB'] = int(self.EntryServerBPort.text())
        dictionary['DeviceID'] = self.EntryDeviceID.text()
        dictionary['ServerSecureTCP'] = self.CheckBoxSecureTCP.isChecked()
        dictionary['DHCP1'] = self.CheckBoxDHCP1.isChecked()
        dictionary['DHCP2'] = self.CheckBoxDHCP2.isChecked()
        dictionary['DeviceIpGW1'] = self.EntryDeviceGW1.text()
        dictionary['DeviceIpGW2'] = self.EntryDeviceGW2.text()
        dictionary['UartUL2'] = self.CheckBoxUseUL2.isChecked()
        dictionary['DectActiveControl'] = self.CheckBoxDectOff.isChecked()
        dictionary['AMEnabled'] = self.CheckBoxSilenceDetector.isChecked()
        dictionary['AMSilenceAudioThreshold'] = self.SpinBoxSilenceDetector.value()
        dictionary['AMSilenceCountThreshold'] = int(self.EntrySilenceTime.text())
        dictionary['UseGW4'] = self.CheckBoxGateWay4.isChecked()
        if self.CheckBoxTimeServers.isChecked():
            dictionary['TimeServers'] = self.CheckBoxTimeServers.text().split(',')
        else:
            dictionary['TimeServers'] = [dictionary['ServerIpAddrA1'], dictionary['ServerIpAddrA2'],
                                            dictionary['ServerIpAddrB1'], dictionary['ServerIpAddrB2']]

    def dict_to_entry(self,dictionary):
        self.update_qlineedit(self.EntryDeviceMAC1, dictionary['MacAddr1'])
        self.update_qlineedit(self.EntryDeviceMAC2, dictionary['MacAddr2'])
        self.update_qlineedit(self.EntryDeviceIP1, dictionary['DeviceIpAddr1'])
        self.update_qlineedit(self.EntryDeviceIP2, dictionary['DeviceIpAddr2'])
        self.update_qlineedit(self.EntryServerAIP1, dictionary['ServerIpAddrA1'])
        self.update_qlineedit(self.EntryServerAIP2, dictionary['ServerIpAddrA2'])
        self.update_qlineedit(self.EntryServerBIP1, dictionary['ServerIpAddrB1'])
        self.update_qlineedit(self.EntryServerBIP2, dictionary['ServerIpAddrB2'])
        self.update_qlineedit(self.EntryDeviceMask1,dictionary['DeviceIpMask1'])
        self.update_qlineedit(self.EntryDeviceMask2, dictionary['DeviceIpMask2'])
        self.update_qlineedit(self.EntryServerMask1,dictionary['ServersIpMask1'])
        self.update_qlineedit(self.EntryServerMask2, dictionary['ServersIpMask2'])
        self.update_qlineedit(self.EntryServerAPort, dictionary['ServerJsonPortA'])
        self.update_qlineedit(self.EntryServerBPort, dictionary['ServerJsonPortB'])
        self.update_qlineedit(self.EntryDeviceGW1, dictionary['DeviceIpGW1'])
        self.update_qlineedit(self.EntryDeviceGW2, dictionary['DeviceIpGW2'])
        self.update_qlineedit(self.EntryDeviceID, dictionary['DeviceID'])
        self.update_qlineedit(self.EntrySilenceTime, dictionary['AMSilenceCountThreshold'])
        self.update_qlineedit(self.EntryTimeServers, dictionary['TimeServers'])
        self.SpinBoxSilenceDetector.setValue(dictionary['AMSilenceAudioThreshold'])
        self.CheckBoxSilenceDetector.setChecked(dictionary['AMEnabled'])
        self.CheckBoxDectOff.setChecked(dictionary['DectActiveControl'])
        self.CheckBoxSecureTCP.setChecked(dictionary['ServerSecureTCP'])
        self.CheckBoxUseUL2.setChecked(dictionary['UartUL2'])
        self.CheckBoxDHCP1.setChecked(dictionary['DHCP1'])
        self.CheckBoxDHCP2.setChecked(dictionary['DHCP2'])
        self.LabelOSName.setText(dictionary['OsName'])

    def update_txt_area(self, text='', change_last_line=False):
        formatted_text = f'[{time.strftime("%H:%M:%S")}] {text}'
        scrollbar = self.TxtArea.verticalScrollBar()
        at_bottom = scrollbar.value() >= (scrollbar.maximum() - 4)
        cursor = self.TxtArea.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        if change_last_line:
            cursor.movePosition(cursor.MoveOperation.StartOfBlock, cursor.MoveMode.KeepAnchor)
            cursor.insertText(formatted_text)
        else:
            if not self.TxtArea.document().isEmpty():
                cursor.insertBlock()
            cursor.insertText(formatted_text)
        if at_bottom:
            self.TxtArea.setTextCursor(cursor)
            scrollbar.setValue(scrollbar.maximum())

    def create_qlineedit(self,need_validation : bool,need_disable : bool, text='', place_holder='', min_width=60, password_mode=False) -> QLineEdit:
        new_entry = QLineEdit()
        new_entry.setProperty("error",False)
        if password_mode:
            new_entry.setEchoMode(QLineEdit.EchoMode.Password)
        new_entry.setText(text)
        new_entry.setPlaceholderText(place_holder)
        new_entry.setMinimumWidth(min_width)
        if need_disable:
            self.AllDisablableElements.append(new_entry)
        if need_validation:
            self.ValidateLineEdits.append(new_entry)
        return new_entry

    def create_qcheckbox(self, need_disable=False, text='', chk_state=False) -> QCheckBox:
        new_chk = QCheckBox(text)
        new_chk.setChecked(chk_state)
        if need_disable:
            self.AllDisablableElements.append(new_chk)
        return new_chk

    def create_qcombobox(self, need_disable : bool, items : list, editable : bool,userData = None) -> QComboBox:
        new_combox = QComboBox()
        if userData is not None:
            for label, iana_id in zip(items, userData):
                new_combox.addItem(label, userData=iana_id)
        else:
            new_combox.addItems(items)
        new_combox.setEditable(editable)
        if need_disable:
            self.AllDisablableElements.append(new_combox)
        return new_combox

    def create_qpushbutton(self, need_disable: bool, text : str) -> QPushButton:
        new_button = QPushButton(text)
        if need_disable:
            self.AllDisablableElements.append(new_button)
        return new_button

    def create_qdoublespinbox(self,need_disable: bool, min_value : float,max_value : float,step : float) -> QDoubleSpinBox:
        new_dsb = QDoubleSpinBox()
        new_dsb.setRange(min_value, max_value)
        new_dsb.setSingleStep(step)
        if need_disable:
            self.AllDisablableElements.append(new_dsb)
        return new_dsb

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle('Fusion')

    window = QMainWindow()
    window.setWindowTitle("TR-804 configurator 02.12.2026")
    # self.resize(550, 600)
    # self.setMinimumSize(450, 500)

    # Шрифт по умолчанию
    app_font = QFont("Tahoma", 11)
    window.setFont(app_font)

    # Центральный виджет и главный layout
    central_widget = QWidget()
    window.setCentralWidget(central_widget)
    NewDevice = SynapseDevice()
    window.show()

    sys.exit(app.exec())