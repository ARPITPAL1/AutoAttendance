content = open('e:/Attendance/hardware/main.py', 'r').read()
lines = content.splitlines()
print('Total lines:', len(lines))

checks = [
    # UART correct pins
    ('UART TX=GP4', 'FP_TX_PIN          = 4'),
    ('UART RX=GP5', 'FP_RX_PIN          = 5'),
    ('UART baudrate 57600', 'FP_BAUDRATE        = 57600'),

    # Buttons
    ('GP12 attendance btn', 'ATTENDANCE_PIN     = 12'),
    ('GP13 registration btn', 'REGISTRATION_PIN   = 13'),

    # Fingerprint — EXACT from working fingerprint.py
    ('fp_capture 1000ms timeout', 'fp_send(b\'\\x01\', timeout_ms=1000)'),
    ('fp_convert function', 'def fp_convert('),
    ('fp_search function', 'def fp_search('),
    ('fp_check_duplicate', 'def fp_check_duplicate('),
    ('fp_create_model', 'def fp_create_model('),
    ('fp_store function', 'def fp_store('),
    ('fp_read_index_page (0x1f)', 'b\'\\x1f\''),
    ('fp_get_next_id from sensor', 'def fp_get_next_id('),

    # LED — all 3 commands
    ('LED cmd 0x52', '\\x52'),
    ('LED cmd 0x12', '\\x12'),
    ('LED cmd 0x35', '\\x35'),
    ('sensor_led_on function', 'def sensor_led_on():'),
    ('LED on at startup', 'sensor_led_on()'),

    # Student/Attendance local DB
    ('get_student function', 'def get_student('),
    ('add_student with verify', 'def add_student('),
    ('mark_local_attendance', 'def mark_local_attendance('),
    ('SUCCESS / ALREADY_MARKED / ERROR', 'ALREADY_MARKED'),
    ('RTC get_timestamp', 'def get_timestamp():'),
    ('Attendance CSV header', 'Fingerprint_ID,Name,Roll_Number,Date,Time'),

    # API
    ('register_device', 'def register_device():'),
    ('send_heartbeat', 'def send_heartbeat():'),
    ('send_attendance', 'def send_attendance('),
    ('offline queue', 'def _queue_offline('),
    ('flush_offline_queue', 'def flush_offline_queue():'),
    ('get_pending_enrollment', 'def get_pending_enrollment():'),
    ('update_enrollment_job', 'def update_enrollment_job('),

    # Enrollment
    ('3 enrollment attempts', 'MAX_ATTEMPTS = 3'),
    ('duplicate fingerprint check', 'Duplicate fingerprint'),
    ('web enrollment function', 'def _run_web_enrollment('),
    ('sensor test function', 'def _run_sensor_test('),

    # Main loop
    ('attendance scan function', 'def _do_attendance_scan():'),
    ('GP13 send request in loop', 'send_registration_request()'),
    ('GP12 button in loop', '_att_btn_pressed()'),
    ('main function', 'def main():'),

    # Safety checks
    ('No blocking input()', None),
    ('No OLED display imports', None),
]

fail = 0
for label, search in checks:
    if search is None:
        if label == 'No blocking input()':
            ok = 'input()' not in content
        elif label == 'No OLED display imports':
            ok = 'from display import' not in content and 'show_startup' not in content
        status = 'PASS' if ok else 'FAIL'
    else:
        found = search in content
        status = 'PASS' if found else 'MISSING'
    if status != 'PASS':
        fail += 1
    marker = '' if status == 'PASS' else ' <<<<'
    print('  {:7s} | {}{}'.format(status, label, marker))

print('\nResult:', 'ALL CHECKS PASSED!' if fail == 0 else '{} check(s) FAILED!'.format(fail))
