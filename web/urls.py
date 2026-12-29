from django.urls import path

from . import auth, views

token = auth.require_token          # D8: POST and export only; the read-only queries stay open

urlpatterns = [
    path("network/", views.api_network, name="api_network"),
    path("state/", views.api_state, name="api_state"),
    path("system/", views.api_system, name="api_system"),
    path("logs/", views.api_logs, name="api_logs"),
    path("packets/", views.api_packets, name="api_packets"),
    path("sensors/history/", views.api_sensor_history, name="api_sensor_history"),
    path("export/<path:kind>/", token(views.api_export), name="api_export"),
    path("pulse/<str:output>/", token(views.api_pulse), name="api_pulse"),
    path("outputs/off/", token(views.api_outputs_off), name="api_outputs_off"),
    path("distance/read/", token(views.api_distance_read), name="api_distance_read"),
    path("radio-lab/", views.api_radio_lab, name="api_radio_lab"),
    path("mesh/test/", token(views.api_mesh_test), name="api_mesh_test"),
    path("sim/reset/", token(views.api_sim_reset), name="api_sim_reset"),
    path("sim/distance/", token(views.api_sim_distance), name="api_sim_distance"),
    path("sim/vibration/", token(views.api_sim_vibration), name="api_sim_vibration"),
    path("sim/remote-alert/", token(views.api_sim_remote_alert), name="api_sim_remote_alert"),
    path("sim/demo/status/", views.api_demo_status, name="api_demo_status"),
    path("sim/demo/start/", token(views.api_demo_start), name="api_demo_start"),
    path("sim/demo/stop/", token(views.api_demo_stop), name="api_demo_stop"),
    path("access/token/", token(views.api_access), name="api_access"),
    path("mode/", token(views.api_mode), name="api_mode"),
    path("tests/", views.api_tests_list, name="api_tests_list"),
    path("tests/run/", token(views.api_tests_run), name="api_tests_run"),
    path("devices/", views.api_devices, name="api_devices"),
    path("devices/scan/", token(views.api_devices_scan), name="api_devices_scan"),
    path("devices/add/", token(views.api_devices_add), name="api_devices_add"),
    path("devices/<str:device_id>/<str:action>/", token(views.api_device_action), name="api_device_action"),
]
