"""
Network diagnostics engine for hospitality venue IT infrastructure.

Covers DNS, DHCP, TCP/IP, VOIP, wireless, HP Aruba switches,
and Sonicwall firewall fault investigation workflows.
"""

from typing import Dict, List, Optional
from models import (
    NetworkFault, NetworkFaultType, DiagnosticResult,
    SAMPLE_NETWORK_FAULTS,
)


# ---------------------------------------------------------------------------
# Remediation playbooks per fault type
# ---------------------------------------------------------------------------

FAULT_REMEDIATIONS: Dict[NetworkFaultType, str] = {
    NetworkFaultType.DNS_RESOLUTION_FAILURE: (
        "1. Verify DNS server is reachable: ping <dns_server_ip>\n"
        "2. Check DNS service on DC: services.msc > DNS Server > Running\n"
        "3. Test resolution: nslookup <hostname> <dns_server_ip>\n"
        "4. Inspect DNS forwarder: dnsmgmt.msc > Properties > Forwarders\n"
        "5. Restart DNS service: net stop dns && net start dns\n"
        "6. Check HP Aruba switch for VLAN DNS helper-address config"
    ),
    NetworkFaultType.DHCP_LEASE_EXPIRED: (
        "1. Run: ipconfig /release && ipconfig /renew on client\n"
        "2. Verify DHCP server reachable from client VLAN\n"
        "3. Check DHCP scope utilisation in DHCP console — expand if >90%\n"
        "4. Verify HP Aruba switch DHCP relay (ip-helper) configured on VLAN interface\n"
        "5. Check DHCP server service: services.msc > DHCP Server\n"
        "6. Review DHCP audit log: C:\\Windows\\System32\\dhcp\\"
    ),
    NetworkFaultType.SWITCH_PORT_DOWN: (
        "1. Check physical cable — reseat both ends\n"
        "2. Log in to HP Aruba switch: ssh admin@<switch_ip>\n"
        "3. Check port status: show interfaces <port_id>\n"
        "4. Check for speed/duplex mismatch: show interfaces <port_id> transceiver\n"
        "5. Bounce port: interface <port_id> > shutdown > no shutdown\n"
        "6. Review switch syslog for link flap events"
    ),
    NetworkFaultType.WIRELESS_AUTH_FAILURE: (
        "1. Check ClearPass health dashboard — certificate expiry\n"
        "2. Verify AP is associated to ClearPass policy: show aaa authentication-server\n"
        "3. Test with known-good credentials\n"
        "4. Review ClearPass Access Tracker for reject reason (RADIUS)\n"
        "5. Check 802.1X supplicant config on client device\n"
        "6. Verify root CA cert distributed to all APs and clients"
    ),
    NetworkFaultType.VOIP_CALL_QUALITY: (
        "1. Check DSCP marking on HP Aruba switch port: show qos dscp-map\n"
        "2. Verify VOIP VLAN QoS policy applied to uplink ports\n"
        "3. Test with SIP OPTIONS ping to PBX\n"
        "4. Check jitter/latency: ping -n 50 <pbx_ip> (look for variance)\n"
        "5. Review SIP trunk utilisation — SIP trunking provider dashboard\n"
        "6. Prioritise DSCP EF (46) on VOIP VLAN across all switch hops"
    ),
    NetworkFaultType.FIREWALL_BLOCK: (
        "1. Log in to Sonicwall: https://<sonicwall_ip>\n"
        "2. Check Access Rules: Firewall > Access Rules > <source_zone> to WAN\n"
        "3. Run packet capture: Investigate > Packet Monitor — filter by source IP\n"
        "4. Check Sonicwall logs: Log > View for BLOCKED entries\n"
        "5. Add allow rule with appropriate service group and logging enabled\n"
        "6. Test connectivity post-rule: curl -v https://<destination>"
    ),
    NetworkFaultType.INTERNET_CONNECTIVITY: (
        "1. Ping ISP gateway: ping <isp_gateway>\n"
        "2. Check WAN interface status on Sonicwall: Network > Interfaces > WAN\n"
        "3. Check ISP line status — contact ISP NOC if WAN interface down\n"
        "4. Verify failover: Sonicwall > Network > WAN Failover & Load Balancing\n"
        "5. Run traceroute: tracert 8.8.8.8 — identify where packets drop\n"
        "6. Check for ISP maintenance windows or outage notifications"
    ),
}


def get_site_impacting_faults(faults: List[NetworkFault]) -> List[NetworkFault]:
    """Return unresolved faults that affect all users at a venue."""
    return [f for f in faults if f.is_site_impacting and not f.resolved]


def get_faults_by_venue(
    faults: List[NetworkFault], venue: str
) -> List[NetworkFault]:
    """Return all faults for a specific venue."""
    return [f for f in faults if f.venue.lower() == venue.lower()]


def get_faults_by_type(
    faults: List[NetworkFault], fault_type: NetworkFaultType
) -> List[NetworkFault]:
    """Return faults of a specific type."""
    return [f for f in faults if f.fault_type == fault_type]


def diagnose_fault(fault: NetworkFault) -> NetworkFault:
    """Enrich a network fault with a remediation playbook."""
    if fault.remediation is None:
        fault.remediation = FAULT_REMEDIATIONS.get(
            fault.fault_type,
            "Refer to vendor documentation or escalate to network team."
        )
    return fault


def diagnose_all_faults(faults: List[NetworkFault]) -> List[NetworkFault]:
    """Apply remediation playbooks to all faults."""
    return [diagnose_fault(f) for f in faults]


def compute_network_health_summary(faults: List[NetworkFault]) -> Dict:
    """Compute overall network health across all venues."""
    unresolved = [f for f in faults if not f.resolved]
    site_impacting = get_site_impacting_faults(faults)

    by_venue: Dict[str, int] = {}
    for f in unresolved:
        by_venue[f.venue] = by_venue.get(f.venue, 0) + 1

    by_type: Dict[str, int] = {}
    for f in unresolved:
        key = f.fault_type.value
        by_type[key] = by_type.get(key, 0) + 1

    return {
        "total_faults": len(faults),
        "unresolved": len(unresolved),
        "site_impacting": len(site_impacting),
        "resolved": len(faults) - len(unresolved),
        "by_venue": by_venue,
        "by_type": by_type,
        "health_score": max(0, 100 - (len(site_impacting) * 30) - (len(unresolved) * 10)),
    }


def build_network_investigation_report(faults: List[NetworkFault]) -> str:
    """Generate a plain-text network investigation report."""
    enriched = diagnose_all_faults(faults)
    summary  = compute_network_health_summary(enriched)
    critical = get_site_impacting_faults(enriched)

    lines = [
        "=" * 60,
        "NETWORK DIAGNOSTICS REPORT",
        "=" * 60,
        f"Total faults    : {summary['total_faults']}",
        f"Unresolved      : {summary['unresolved']}",
        f"Site-impacting  : {summary['site_impacting']}",
        f"Health score    : {summary['health_score']}/100",
        "",
    ]

    if critical:
        lines.append("SITE-IMPACTING — PRIORITY RESPONSE REQUIRED:")
        for f in critical:
            lines.append(f"  ! [{f.venue}] {f.fault_type.value} — {f.affected}")
            lines.append(f"    Detail: {f.detail}")
            if f.remediation:
                lines.append(f"    First step: {f.remediation.split(chr(10))[0]}")
        lines.append("")

    lines.append("ALL UNRESOLVED FAULTS:")
    for f in enriched:
        if not f.resolved:
            lines.append(f"  • [{f.venue}] {f.fault_id} {f.fault_type.value} — {f.affected}")

    return "\n".join(lines)


if __name__ == "__main__":
    print(build_network_investigation_report(SAMPLE_NETWORK_FAULTS))
