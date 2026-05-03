# MikroTik RouterBOARD Health Auto Discovery

A Home Assistant custom integration for MikroTik RouterBOARD health monitoring. It lets you add a RouterBOARD from **Settings -> Devices & services -> Add Integration -> MikroTik RouterBOARD Health**, then discovers supported health sensors automatically.

The integration uses RouterOS API for device identification and health discovery, then uses SNMP to poll verified health OIDs. Users do not need to find OIDs manually or maintain YAML sensor definitions.

## Why This Exists

MikroTik health OID support varies by RouterBOARD model and RouterOS version. Some devices expose voltage and temperature only, while others expose fans, PoE, PSU, power, SFP, or additional board rails. This integration discovers what the specific device supports and creates only valid entities.

## Supported Devices

This project targets MikroTik RouterBOARD devices running RouterOS with:

- RouterOS API enabled and reachable from Home Assistant.
- SNMP enabled and reachable from Home Assistant.
- Health values exposed through `/system health` and/or MikroTik enterprise SNMP OIDs.

Real device coverage still needs broad testing across RouterOS v6, RouterOS v7, CRS, CCR, hAP, RB, LHG, and PoE-capable models.

## Installation Through HACS

1. Add this repository as a custom HACS integration repository.
2. Install **MikroTik RouterBOARD Health Auto Discovery**.
3. Restart Home Assistant.
4. Go to **Settings -> Devices & services -> Add Integration**.
5. Search for **MikroTik RouterBOARD Health**.

## Manual Installation

Copy this folder into Home Assistant:

```text
custom_components/mikrotik_routerboard_health
```

Then restart Home Assistant and add the integration through the UI.

## MikroTik Setup

Enable SNMP:

```routeros
/snmp set enabled=yes
/snmp community add name=homeassistant addresses=192.168.2.0/24 read-access=yes
```

Create a read-only API user:

```routeros
/user group add name=homeassistant policy=read,api,!local,!telnet,!ssh,!ftp,!reboot,!write,!policy,!test,!winbox,!password,!web,!sniff,!sensitive,!romon,!rest-api
/user add name=homeassistant group=homeassistant password=CHANGE_ME
```

Check OID discovery manually:

```routeros
/system health print oid
```

## Home Assistant Setup

Add the integration and enter:

- Host/IP address
- RouterOS API username
- RouterOS API password
- API port, default `8728`
- Use API SSL/TLS, default `false`
- SNMP community, default `public`
- SNMP version, default `v2c`
- SNMP port, default `161`
- Poll interval, default `60` seconds

The integration validates RouterOS API access, reads device identity and metadata, discovers health OIDs, verifies SNMP readings, and prevents duplicate entries using serial number, MAC address, or identity fallback.

## Discovery

The integration attempts:

1. `/system identity print`
2. `/system resource print`
3. `/system routerboard print`
4. `/interface ethernet print`
5. `/system health print`
6. `/system health print oid`

If `/system health print oid` returns exact OIDs, those are preferred. If it is unavailable, the integration tests known MikroTik health OIDs and creates entities only when SNMP returns a valid value.

Known fallback OIDs include:

- Input voltage: `1.3.6.1.4.1.14988.1.1.3.8.0`
- Temperature: `1.3.6.1.4.1.14988.1.1.3.10.0`
- Processor temperature: `1.3.6.1.4.1.14988.1.1.3.11.0`
- 3.3V rail: `1.3.6.1.4.1.14988.1.1.3.2.0`
- 5V rail: `1.3.6.1.4.1.14988.1.1.3.3.0`
- 12V rail: `1.3.6.1.4.1.14988.1.1.3.4.0`

## Available Sensor Types

Depending on device support, entities may include:

- Voltage: input voltage, board voltage, 3.3V rail, 5V rail, 12V rail, PSU voltage, PoE voltage
- Temperature: board temperature, CPU temperature, SFP temperature, general temperature
- Current and power: PoE current, PSU current, power consumption
- Fan: fan speed, active fan, fan state
- Status: RouterOS version, firmware version, board name, uptime, device identity
- Binary sensor: device online

Each sensor has a unique ID based on serial number when available, then MAC address, then identity fallback. SNMP-backed sensors include attributes for OID, source, raw value, and discovery method.

## Options

The options flow supports:

- Poll interval
- SNMP community
- SNMP port
- API port
- API SSL/TLS
- Enabled sensor groups
- Rediscovery by saving options, which reloads the entry and runs discovery again

## Example Dashboard Card

```yaml
type: entities
title: MikroTik RouterBOARD
entities:
  - entity: binary_sensor.example_router_online
    name: Online
  - entity: sensor.example_router_input_voltage
    name: Voltage
  - entity: sensor.example_router_temperature
    name: Temperature
  - entity: sensor.example_router_processor_temperature
    name: CPU Temperature
```

## Example Low-Voltage Automation

```yaml
alias: MikroTik Low Voltage Alert
trigger:
  - platform: numeric_state
    entity_id:
      - sensor.example_router_voltage
    below: 22
action:
  - service: notify.mobile_app_phone
    data:
      title: MikroTik Low Voltage
      message: "{{ trigger.to_state.name }} is low: {{ trigger.to_state.state }}V"
```

## Screenshots

Placeholder paths:

- `screenshots/config-flow.png`
- `screenshots/device-page.png`
- `screenshots/entities.png`

## Troubleshooting

Enable debug logging:

```yaml
logger:
  default: info
  logs:
    custom_components.mikrotik_routerboard_health: debug
```

Common checks:

- Confirm Home Assistant can reach TCP port `8728` or your configured API port.
- Confirm Home Assistant can reach UDP port `161`.
- Confirm the RouterOS user has `read` and `api` policy.
- Confirm SNMP is enabled and the community allows the Home Assistant IP.
- Run `/system health print oid` on the router to see whether direct OID discovery is available.
- Check Home Assistant Repairs for unreachable device, authentication, or SNMP polling issues.

The integration redacts passwords and SNMP communities in diagnostics and logs.

## Security Recommendations

- Use a dedicated read-only RouterOS API user.
- Restrict SNMP community access to the Home Assistant IP or subnet.
- Avoid using the default `public` community on production networks.
- Use API TLS where supported and practical.
- Do not reuse administrative RouterOS credentials.

## Known Limitations

- SNMP v2c is implemented first. SNMP v3 is a good future addition.
- MikroTik health OID shape varies. Some RouterOS API OID rows may need real-device tuning.
- Fan, PSU, PoE, and SFP coverage depends on what the RouterBOARD exposes through RouterOS and SNMP.
- The integration validates SNMP values before creating entities, so hidden or firewalled OIDs will not appear.

## Future Roadmap

- Add SNMP v3 support.
- Expand known OID catalog from real hardware reports.
- Add richer PoE and SFP table walking.
- Add API-only polling mode for RouterOS versions that expose complete health values.
- Add formal pytest coverage with Home Assistant test helpers.
- Add screenshots from a real Home Assistant setup.
