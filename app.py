
import math
import os
import io
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import streamlit as st

plt.rcParams["font.sans-serif"] = "DejaVu Sans"
plt.rcParams["axes.edgecolor"] = "#CCCCCC"
plt.rcParams["axes.linewidth"] = 0.8


def uraikan_miring(nilai, sudut):
    rad = math.radians(sudut)
    px = nilai * math.cos(rad)
    py = nilai * math.sin(rad)
    return px, py


def normalisasi_tumpuan(teks_tumpuan):
    t = str(teks_tumpuan).strip().lower()
    if "rol" in t and "sendi" in t:
        return "roll_sendi" if t.startswith("rol") else "sendi_roll"
    if "kantilever" in t and ("kiri" in t or "left" in t):
        return "kantilever_kiri"
    if "kantilever" in t and ("kanan" in t or "right" in t):
        return "kantilever_kanan"
    return t


def hitung_reaksi_statis_tertentu(L, tumpuan, beban_rows):
    sum_fx = 0.0
    sum_fy = 0.0
    sum_ma_eksternal = 0.0
    sum_mb_eksternal = 0.0

    for b in beban_rows:
        jenis, nilai, pos, sudut, q_akhir, pos_akhir = b

        if jenis == "titik":
            sum_fy += nilai
            sum_ma_eksternal += nilai * pos
            sum_mb_eksternal += nilai * (L - pos)

        elif jenis == "miring":
            px, py = uraikan_miring(nilai, sudut)
            sum_fx += px
            sum_fy += py
            sum_ma_eksternal += py * pos
            sum_mb_eksternal += py * (L - pos)

        elif jenis == "merata":
            w_tot = nilai * L
            sum_fy += w_tot
            sum_ma_eksternal += w_tot * (L / 2)
            sum_mb_eksternal += w_tot * (L / 2)

        elif jenis == "merata_sebagian":
            a = max(0.0, min(pos, pos_akhir))
            b_pos = min(L, max(pos, pos_akhir))
            panjang = max(0.0, b_pos - a)
            w_tot = nilai * panjang
            tengah = a + panjang / 2
            sum_fy += w_tot
            sum_ma_eksternal += w_tot * tengah
            sum_mb_eksternal += w_tot * (L - tengah)

        elif jenis == "segitiga":
            a = max(0.0, min(pos, pos_akhir))
            b_pos = min(L, max(pos, pos_akhir))
            panjang = max(0.0, b_pos - a)
            w_tot = 0.5 * q_akhir * panjang
            tengah = a + (2 / 3) * panjang
            sum_fy += w_tot
            sum_ma_eksternal += w_tot * tengah
            sum_mb_eksternal += w_tot * (L - tengah)

    HA = VA = MA = HB = VB = MB = 0.0

    if tumpuan == "sendi_roll":
        HA = -sum_fx
        VB = sum_ma_eksternal / L
        VA = sum_fy - VB

    elif tumpuan == "roll_sendi":
        HB = -sum_fx
        VB = sum_ma_eksternal / L
        VA = sum_fy - VB

    elif tumpuan == "kantilever_kiri":
        HA = -sum_fx
        VA = sum_fy
        MA = -sum_ma_eksternal

    elif tumpuan == "kantilever_kanan":
        HB = -sum_fx
        VB = sum_fy
        MB = sum_mb_eksternal

    return HA, VA, MA, HB, VB, MB


def hitung_keadaan(x, L, tumpuan, reaksi, beban_rows,
                   include_beban_di_x=True,
                   include_reaksi_kanan=False):

    HA, VA, MA, HB, VB, MB = reaksi
    tol = 1e-9

    n_val = HA
    d_val = VA
    m_val = MA + VA * x

    for b in beban_rows:
        jenis, nilai, pos, sudut, q_akhir, pos_akhir = b
        aktif = (x >= pos - tol) if include_beban_di_x else (x > pos + tol)

        if jenis == "titik":
            if aktif:
                d_val -= nilai
            if x > pos + tol:
                m_val -= nilai * (x - pos)

        elif jenis == "miring":
            px, py = uraikan_miring(nilai, sudut)
            if aktif:
                n_val += px
                d_val -= py
            if x > pos + tol:
                m_val -= py * (x - pos)

        elif jenis == "merata":
            d_val -= nilai * x
            m_val -= 0.5 * nilai * x ** 2

        elif jenis == "merata_sebagian":
            a = max(0.0, min(pos, pos_akhir))
            b_pos = min(L, max(pos, pos_akhir))
            if x > a + tol:
                panjang = max(0.0, min(x, b_pos) - a)
                w = nilai * panjang
                lengan = (x - a) - 0.5 * panjang
                d_val -= w
                m_val -= w * lengan

        elif jenis == "segitiga":
            a = max(0.0, min(pos, pos_akhir))
            b_pos = min(L, max(pos, pos_akhir))
            panjang = b_pos - a

            if x > a + tol and panjang > 0:
                x_lokal = min(x, b_pos) - a
                q_x = q_akhir * (x_lokal / panjang)
                w = 0.5 * q_x * x_lokal

                if x > b_pos:
                    lengan = (x - b_pos) + (panjang - (2 / 3) * x_lokal)
                else:
                    lengan = x_lokal / 3

                d_val -= w
                m_val -= w * lengan

    if include_reaksi_kanan and abs(x - L) <= tol:
        n_val += HB
        d_val += VB
        m_val += MB

    n_val = 0.0 if abs(n_val) < 1e-9 else n_val
    d_val = 0.0 if abs(d_val) < 1e-9 else d_val
    m_val = 0.0 if abs(m_val) < 1e-9 else m_val

    return n_val, d_val, m_val


def gambar_sketsa_balok(ax, L, tumpuan, beban_rows, reaksi):
    HA, VA, MA, HB, VB, MB = reaksi

    ax.set_xlim(-1.2, L + 1.2)
    ax.set_ylim(-1.6, 2.4)
    ax.axis("off")

    ax.set_title(
        "Sketsa Pembebanan dan Reaksi Perletakan",
        fontsize=11,
        fontweight="bold"
    )

    ax.plot([0, L], [0, 0], color="#2C3E50", linewidth=6)

    ax.text(
        L / 2, -0.35, f"L = {L} m",
        ha="center", va="top",
        fontsize=9, fontweight="bold"
    )

    if tumpuan in ("sendi_roll", "roll_sendi"):
        if tumpuan.startswith("sendi"):
            tri = patches.Polygon(
                [[0, 0], [-0.3, -0.45], [0.3, -0.45]],
                closed=True, facecolor="#E74C3C", edgecolor="black"
            )
            ax.add_patch(tri)
        else:
            circ = patches.Circle(
                (0, -0.22), 0.22,
                facecolor="#3498DB", edgecolor="black"
            )
            ax.add_patch(circ)

        if tumpuan.endswith("roll"):
            circ = patches.Circle(
                (L, -0.22), 0.22,
                facecolor="#3498DB", edgecolor="black"
            )
            ax.add_patch(circ)
        else:
            tri = patches.Polygon(
                [[L, 0], [L-0.3, -0.45], [L+0.3, -0.45]],
                closed=True, facecolor="#E74C3C", edgecolor="black"
            )
            ax.add_patch(tri)

    elif tumpuan == "kantilever_kiri":
        ax.plot([0, 0], [-0.6, 0.6], color="#2C3E50", linewidth=8)

    elif tumpuan == "kantilever_kanan":
        ax.plot([L, L], [-0.6, 0.6], color="#2C3E50", linewidth=8)

    if abs(VA) > 1e-3:
        ax.annotate(
            f"VA={VA:.2f} kN",
            xy=(0, -0.5), xytext=(0, -1.3),
            ha="center", fontsize=8,
            arrowprops=dict(arrowstyle="->", color="green")
        )

    if abs(VB) > 1e-3:
        ax.annotate(
            f"VB={VB:.2f} kN",
            xy=(L, -0.5), xytext=(L, -1.3),
            ha="center", fontsize=8,
            arrowprops=dict(arrowstyle="->", color="green")
        )

    for b in beban_rows:
        jenis, nilai, pos, sudut, q_akhir, pos_akhir = b

        if jenis == "titik":
            ax.annotate(
                f"{nilai:.1f} kN",
                xy=(pos, 0.05), xytext=(pos, 1.3),
                ha="center",
                arrowprops=dict(arrowstyle="->", color="red")
            )

        elif jenis == "miring":
            rad = math.radians(sudut)
            dx = -0.9 * math.cos(rad)
            dy = 0.9 * math.sin(rad)

            ax.annotate(
                f"{nilai:.1f} kN ({sudut}°)",
                xy=(pos, 0.05),
                xytext=(pos + dx, 0.2 + dy),
                ha="center",
                arrowprops=dict(arrowstyle="->", color="purple")
            )

        elif jenis == "merata_sebagian":
            rect = patches.Rectangle(
                (pos, 0.05), pos_akhir - pos, 0.65,
                facecolor="#F39C12", alpha=0.35
            )
            ax.add_patch(rect)
            ax.text(
                (pos + pos_akhir) / 2, 0.85,
                f"q = {nilai:.1f} kN/m",
                ha="center", fontsize=8
            )

        elif jenis == "segitiga":
            poly = patches.Polygon(
                [[pos, 0.05], [pos_akhir, 0.05], [pos_akhir, 0.85]],
                closed=True, facecolor="#16A085", alpha=0.35
            )
            ax.add_patch(poly)
            ax.text(
                (pos + pos_akhir) / 2, 0.95,
                f"q maks = {q_akhir:.1f} kN/m",
                ha="center", fontsize=8
            )


# =========================
# TAMPILAN STREAMLIT
# =========================

st.set_page_config(
    page_title="Analisis Balok",
    page_icon="🏗️",
    layout="wide"
)

st.title("🏗️ Dashboard Analisis Balok")
st.caption("Program Statika dan Pemrograman Teknik Sipil")

st.sidebar.header("Pengaturan Balok")

L = st.sidebar.number_input(
    "Panjang balok (m)",
    min_value=1.0,
    max_value=100.0,
    value=10.0,
    step=0.5
)

pembagi = st.sidebar.slider(
    "Jumlah pembagian balok",
    min_value=10,
    max_value=200,
    value=50
)

pilihan_tumpuan = {
    "Sendi - Rol": "sendi_roll",
    "Rol - Sendi": "roll_sendi",
    "Kantilever Kiri": "kantilever_kiri",
    "Kantilever Kanan": "kantilever_kanan"
}

nama_tumpuan = st.sidebar.selectbox(
    "Jenis tumpuan",
    list(pilihan_tumpuan.keys())
)

tumpuan = pilihan_tumpuan[nama_tumpuan]

st.subheader("Pengaturan Beban")

jumlah_beban = st.number_input(
    "Jumlah beban",
    min_value=1,
    max_value=12,
    value=1,
    step=1
)

beban_rows = []

for i in range(int(jumlah_beban)):
    with st.expander(f"Beban #{i+1}", expanded=True):

        jenis = st.selectbox(
            "Jenis beban",
            [
                "titik",
                "miring",
                "merata_sebagian",
                "segitiga"
            ],
            key=f"jenis_{i}"
        )

        nilai = st.number_input(
            "Besar beban (kN atau kN/m)",
            min_value=0.0,
            value=10.0,
            step=0.5,
            key=f"nilai_{i}"
        )

        posisi = st.number_input(
            "Posisi awal (m)",
            min_value=0.0,
            max_value=float(L),
            value=min(float(L)/2, float(L)),
            step=0.1,
            key=f"posisi_{i}"
        )

        sudut = 0.0
        posisi_akhir = 0.0
        q_akhir = 0.0

        if jenis == "miring":
            sudut = st.number_input(
                "Sudut beban (derajat)",
                min_value=0.0,
                max_value=360.0,
                value=45.0,
                key=f"sudut_{i}"
            )

        if jenis in ("merata_sebagian", "segitiga"):
            posisi_akhir = st.number_input(
                "Posisi akhir (m)",
                min_value=0.0,
                max_value=float(L),
                value=float(L),
                step=0.1,
                key=f"akhir_{i}"
            )

        if jenis == "segitiga":
            q_akhir = nilai
            nilai = 0.0

        beban_rows.append([
            jenis, nilai, posisi, sudut, q_akhir, posisi_akhir
        ])


# =========================
# PERHITUNGAN
# =========================

reaksi = hitung_reaksi_statis_tertentu(
    L, tumpuan, beban_rows
)

HA, VA, MA, HB, VB, MB = reaksi

st.divider()
st.subheader("Hasil Reaksi Tumpuan")

kolom = st.columns(6)

hasil_reaksi = [
    ("HA", HA, "kN"),
    ("VA", VA, "kN"),
    ("MA", MA, "kNm"),
    ("HB", HB, "kN"),
    ("VB", VB, "kN"),
    ("MB", MB, "kNm")
]

for kol, (nama, nilai, satuan) in zip(kolom, hasil_reaksi):
    kol.metric(nama, f"{nilai:.2f} {satuan}")


# =========================
# GRAFIK N, D, M
# =========================

jarak = [
    round((L / pembagi) * i, 3)
    for i in range(pembagi + 1)
]

pos_lompat = [
    round(b[2], 3)
    for b in beban_rows
    if b[0] in ("titik", "miring")
]

semua_x = sorted(
    set(jarak + pos_lompat + [0.0, round(L, 3)])
)

x_N, N_list = [], []
x_D, D_list = [], []
x_M, M_list = [], []

for x in semua_x:
    is_akhir = abs(x - L) < 1e-6
    ada_lompat = any(abs(x - p) < 1e-6 for p in pos_lompat)

    if is_akhir:
        if ada_lompat:
            ns, ds, _ = hitung_keadaan(
                x, L, tumpuan, reaksi, beban_rows, False, False
            )
            x_N.append(x)
            N_list.append(ns)
            x_D.append(x)
            D_list.append(ds)

        n1, d1, _ = hitung_keadaan(
            x, L, tumpuan, reaksi, beban_rows, True, False
        )
        n2, d2, _ = hitung_keadaan(
            x, L, tumpuan, reaksi, beban_rows, True, True
        )

        x_N.extend([x, x])
        N_list.extend([n1, n2])
        x_D.extend([x, x])
        D_list.extend([d1, d2])

    elif ada_lompat:
        nk, dk, _ = hitung_keadaan(
            x, L, tumpuan, reaksi, beban_rows, False, False
        )
        nn, dn, _ = hitung_keadaan(
            x, L, tumpuan, reaksi, beban_rows, True, False
        )

        x_N.extend([x, x])
        N_list.extend([nk, nn])
        x_D.extend([x, x])
        D_list.extend([dk, dn])

    else:
        nv, dv, _ = hitung_keadaan(
            x, L, tumpuan, reaksi, beban_rows, True, False
        )

        x_N.append(x)
        N_list.append(nv)
        x_D.append(x)
        D_list.append(dv)

    if is_akhir and abs(MB) > 1e-9:
        _, _, m1 = hitung_keadaan(
            x, L, tumpuan, reaksi, beban_rows, True, False
        )
        _, _, m2 = hitung_keadaan(
            x, L, tumpuan, reaksi, beban_rows, True, True
        )

        x_M.extend([x, x])
        M_list.extend([m1, m2])

    else:
        _, _, mv = hitung_keadaan(
            x, L, tumpuan, reaksi, beban_rows, True, True
        )

        x_M.append(x)
        M_list.append(mv)


st.divider()
st.subheader("Diagram Analisis Balok")

fig, axes = plt.subplots(
    4, 1,
    figsize=(12, 13),
    gridspec_kw={"height_ratios": [1.1, 1, 1.2, 1.2]}
)

plt.subplots_adjust(hspace=0.45)

gambar_sketsa_balok(
    axes[0], L, tumpuan, beban_rows, reaksi
)

axes[1].plot(x_N, N_list, color="#E67E22", lw=2)
axes[1].fill_between(x_N, N_list, color="#E67E22", alpha=0.25)
axes[1].axhline(0, color="#333333", lw=1)
axes[1].set_title("Bidang Gaya Normal (N)")
axes[1].set_ylabel("N (kN)")
axes[1].grid(True, linestyle="--", alpha=0.5)

axes[2].plot(x_D, D_list, color="#27AE60", lw=2)
axes[2].fill_between(x_D, D_list, color="#27AE60", alpha=0.25)
axes[2].axhline(0, color="#333333", lw=1)
axes[2].set_title("Bidang Gaya Lintang (D)")
axes[2].set_ylabel("D (kN)")
axes[2].grid(True, linestyle="--", alpha=0.5)

axes[3].plot(x_M, M_list, color="#2980B9", lw=2)
axes[3].fill_between(x_M, M_list, color="#2980B9", alpha=0.25)
axes[3].axhline(0, color="#333333", lw=1)
axes[3].invert_yaxis()
axes[3].set_title("Bidang Momen Lentur (M)")
axes[3].set_xlabel("Jarak x (m)")
axes[3].set_ylabel("M (kNm)")
axes[3].grid(True, linestyle="--", alpha=0.5)

st.pyplot(fig)

# =========================
# UNDUH HASIL
# =========================

gambar = io.BytesIO()
fig.savefig(gambar, format="png", dpi=150, bbox_inches="tight")
gambar.seek(0)

st.download_button(
    "📥 Unduh Grafik PNG",
    data=gambar,
    file_name="grafik_analisis_balok.png",
    mime="image/png"
)

data = pd.DataFrame({
    "Jarak (m)": x_M,
    "Momen (kNm)": M_list
})

st.download_button(
    "📥 Unduh Data Momen CSV",
    data=data.to_csv(index=False).encode("utf-8"),
    file_name="hasil_momen.csv",
    mime="text/csv"
)
