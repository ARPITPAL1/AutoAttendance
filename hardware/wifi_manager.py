
import network
import time
from secrets import WIFI_NETWORKS

wlan = network.WLAN(network.STA_IF)


def connect_wifi(timeout=15):

    wlan.active(True)
    print("\nScanning available Wi-Fi networks...")

    try:
        available = wlan.scan()
    except Exception as e:
        print("Wi-Fi scan error:", e)
        return None

    # Match saved networks and collect signal strengths
    candidates = []

    for item in available:
        ssid = item[0].decode("utf-8")
        rssi = item[3]

        for saved in WIFI_NETWORKS:
            if ssid == saved["ssid"]:
                candidates.append({
                    "ssid": ssid,
                    "password": saved["password"],
                    "rssi": rssi
                })

    # Sort strongest signal first (higher RSSI is stronger)
    candidates.sort(key=lambda x: x["rssi"], reverse=True)

    if not candidates:
        print("No saved Wi-Fi network found nearby.")
        return None

    print("\nAvailable saved networks:")

    for item in candidates:
        print(item["ssid"], "Signal:", item["rssi"], "dBm")

    # Try networks from strongest to weakest
    for item in candidates:

        ssid = item["ssid"]
        password = item["password"]

        print("\nTrying:", ssid)

        try:
            if wlan.isconnected():
                wlan.disconnect()
                time.sleep(1)

            if password:
                wlan.connect(ssid, password)
            else:
                wlan.connect(ssid)

            start = time.time()

            while not wlan.isconnected():
                if time.time() - start >= timeout:
                    print("Connection failed:", ssid)
                    wlan.disconnect()
                    break

                time.sleep(1)

            if wlan.isconnected():
                print("\nWi-Fi connected successfully!")
                print("Network:", ssid)
                print("Signal:", item["rssi"], "dBm")
                print("IP Address:", wlan.ifconfig()[0])
                return wlan

        except Exception as e:
            print("Connection error:", e)

    print("\nCould not connect to any saved network.")
    return None


def disconnect_wifi():

    try:
        if wlan.isconnected():
            wlan.disconnect()
            print("Wi-Fi disconnected.")
    except Exception as e:
        print("Wi-Fi disconnect error:", e)


def wifi_status():
    return wlan.isconnected()


def get_ip_address():

    if wlan.isconnected():
        return wlan.ifconfig()[0]

    return None
