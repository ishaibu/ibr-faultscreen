"""Independent recheck of the SLG sequence impedances with pandapower (IEC 60909).

Builds the IEEE 39-bus case in pandapower with the same sequence data and the
simplifications of IEC 60909 (no loads, no line charging, no fixed shunts,
nominal tap ratios), runs pandapower's three-phase and single-phase short-
circuit calculations, and compares them with IBR-FaultScreen's own sequence
networks built under the same simplifications. pandapower's "min" case is used:
voltage factor c = 1.0 and no transformer correction factor, so both sides use a
1.0 pu pre-fault voltage and the same impedances.

Run:  python tools/check_sequence_pandapower.py
"""
import sys, warnings
import numpy as np
warnings.filterwarnings("ignore")
import pandapower as pp
import pandapower.shortcircuit as sc

from ibr_faultscreen.case import build_system, read_case, remove_events
from ibr_faultscreen import sequence as sq

SB = 100.0


def main(tol=0.005):
    sheets = read_case(); remove_events(sheets)
    L = sheets["Line"]
    L["tap"] = 1.0; L["b"] = 0.0
    sheets["PQ"] = sheets["PQ"].iloc[0:0]
    sheets.pop("Shunt", None)
    system = build_system(sheets)
    data = sq.load_sequence_data()
    net_seq = sq.build_sequence_networks(system, data)

    bus_ids = list(system.Bus.idx.v); vn = dict(zip(bus_ids, system.Bus.Vn.v))
    net = pp.create_empty_network(sn_mva=SB)
    pb = {b: pp.create_bus(net, vn_kv=float(vn[b]), name=str(b)) for b in bus_ids}
    g = system.GENROU
    gen_bus = set(g.bus.v)
    for b, ra, x2 in zip(g.bus.v, g.ra.v, g.xd2.v):
        z = abs(complex(ra, x2))
        # pandapower ext_grid: Z = c * Vn^2 / S_sc. The "min" case is used: its voltage
        # factor is c = 1.0 at high voltage and it applies no transformer correction
        # factor K_T (IEC 60909-0 applies K_T in the max case only).
        pp.create_ext_grid(net, pb[b], s_sc_max_mva=SB / z, rx_max=ra / x2,
                           x0x_max=data.direct_machine_x0_over_x2, r0x0_max=ra / x2,
                           s_sc_min_mva=SB / z, rx_min=ra / x2,
                           x0x_min=data.direct_machine_x0_over_x2, r0x0_min=ra / x2)
    l = system.Line
    xcount = {}
    for b1, b2, t in zip(l.bus1.v, l.bus2.v, l.trans.v):
        if t:
            for b in (b1, b2): xcount[b] = xcount.get(b, 0) + 1
    for b1, b2, r, x, t in zip(l.bus1.v, l.bus2.v, l.r.v, l.x.v, l.trans.v):
        if not t:
            zb = vn[b1] ** 2 / SB
            pp.create_line_from_parameters(
                net, pb[b1], pb[b2], length_km=1.0, r_ohm_per_km=r * zb, x_ohm_per_km=x * zb,
                c_nf_per_km=0.0, max_i_ka=10.0, r0_ohm_per_km=r * zb * data.line_r0_over_r1,
                x0_ohm_per_km=x * zb * data.line_x0_over_x1, c0_nf_per_km=0.0)
            continue
        gen_side = [b for b in (b1, b2) if b in gen_bus and xcount.get(b, 0) == 1]
        if gen_side:
            lv = gen_side[0]; hv = b2 if lv == b1 else b1; vg = "YNd"
        else:
            hv, lv = (b1, b2) if vn[b1] >= vn[b2] else (b2, b1); vg = "YNyn"
        vk = abs(complex(r, x)) * 100; vkr = r * 100
        pp.create_transformer_from_parameters(
            net, pb[hv], pb[lv], sn_mva=SB, vn_hv_kv=float(vn[hv]), vn_lv_kv=float(vn[lv]),
            vk_percent=vk, vkr_percent=vkr, pfe_kw=0, i0_percent=0, shift_degree=0,
            vector_group=vg, vk0_percent=vk, vkr0_percent=vkr, mag0_percent=1e9,
            mag0_rx=0, si0_hv_partial=0.5)
    # min case corrects line resistance to its end temperature; 20 C = no change
    net.line["endtemp_degree"] = 20.0
    fault_buses = [b for b in bus_ids if b not in gen_bus]
    worst = 0.0
    rows = []
    for fault in ("3ph", "1ph"):
        sc.calc_sc(net, fault=fault, case="min")
        for b in fault_buses:
            ib = SB / (np.sqrt(3) * vn[b])                        # kA base
            ipp = net.res_bus_sc.loc[pb[b], "ikss_ka"] / ib       # pu (c = 1.0 in the min case)
            z2, z0 = net_seq.thevenin(b)
            z1 = z2                                              # X2 = xd2 and no loads: Z1 = Z2
            mine = 1 / abs(z1) if fault == "3ph" else 3 / abs(z1 + z2 + z0)
            err = abs(mine - ipp) / ipp
            worst = max(worst, err)
            rows.append((fault, b, mine, ipp, err))
    for f, b, m, p, e in rows:
        print(f"{f}  bus {b:>2}  IBR-FaultScreen {m:8.3f} pu   pandapower {p:8.3f} pu   diff {100*e:6.3f} %")
    print(f"largest difference: {100*worst:.2e} %  (tolerance {100*tol:.1f} %)")
    return 0 if worst <= tol else 1


if __name__ == "__main__":
    sys.exit(main())
