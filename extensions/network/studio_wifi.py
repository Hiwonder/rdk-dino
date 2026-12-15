"""为 WonderDuck Studio 提供本机 Wi-Fi 配网和局域网发现。"""

import logging
from socketserver import UDPServer
import threading

from wifi_manager import (
    DISCOVERY_TYPE,
    HOTSPOT_PREFIX,
    PASSWORD_PATH,
    STATE_PATH,
    Controller,
    DiscoveryHandler,
    ProvisionHandler,
    ResetHandler,
    StateStore,
    ThreadingTCPServer,
    device_id,
)
from wifi_network import NetworkManager


def main():
    """监听广播发现，同时将能改变网络状态的接口限制在本机。"""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    identity = device_id()
    name = HOTSPOT_PREFIX + identity
    password = PASSWORD_PATH.read_text(encoding="utf-8").rstrip("\r\n")
    controller = Controller(NetworkManager(), StateStore(STATE_PATH), name, password)
    with (
        UDPServer(("0.0.0.0", 9027), DiscoveryHandler) as discovery,
        ThreadingTCPServer(("127.0.0.1", 9026), ProvisionHandler) as provisioning,
        ThreadingTCPServer(("127.0.0.1", 9028), ResetHandler) as reset,
    ):
        discovery.response = f"{DISCOVERY_TYPE}:{identity}\n".encode("utf-8")
        provisioning.controller = controller
        reset.controller = controller
        for server in (discovery, provisioning, reset):
            threading.Thread(target=server.serve_forever, daemon=True).start()
        logging.info("Studio Wi-Fi 本机配网已就绪，局域网发现监听 UDP 9027")
        while True:
            controller.process_action(controller.actions.get())


if __name__ == "__main__":
    main()
