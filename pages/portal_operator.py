

#=====portal_operator.py=========

import streamlit as st

from repositories.operatori_repository import (
    OPTIUNI_STARE_MASINA_OP,
    OPTIUNI_URGENTA_OP,
    OperatoriRepository,
    SesizariOperatoriRepository,
)


def _extrage_query_int(cheie: str) -> int | None:
    val = st.query_params.get(cheie)
    if val is None:
        return None
    try:
        return int(str(val).strip())
    except (ValueError, TypeError):
        return None


def _identifica_operator(operatori_activi: list[dict]) -> dict | None:
    if not operatori_activi:
        st.warning("⚠️ Nu există operatori activi definiți în sistem. Contactează biroul pentru configurare.")
        return None

    op_map_id = {int(op["id"]): op for op in operatori_activi}
    op_map_lbl = {f"{op['nume']} — {op['firma_nume']}": op for op in operatori_activi}
    opt_lbl = list(op_map_lbl.keys())

    qp_op_id = _extrage_query_int("op")
    if qp_op_id in op_map_id and "mod_op_sel_lbl" not in st.session_state:
        op_qr = op_map_id[qp_op_id]
        st.session_state["mod_op_sel_lbl"] = f"{op_qr['nume']} — {op_qr['firma_nume']}"

    if st.session_state.get("mod_op_sel_lbl") not in opt_lbl:
        st.session_state["mod_op_sel_lbl"] = opt_lbl[0]

    sel_lbl = st.selectbox(
        "👤 Selectează Operatorul",
        options=opt_lbl,
        key="mod_op_sel_lbl",
    )
    operator_sel = op_map_lbl[sel_lbl]

    cod_necesar = str(operator_sel.get("cod_acces") or "").strip()
    if cod_necesar:
        auth_key = f"mod_op_auth_{operator_sel['id']}"
        if not st.session_state.get(auth_key, False):
            with st.form(f"form_pin_op_{operator_sel['id']}"):
                pin_introdus = st.text_input("🔑 Cod acces / PIN operator", type="password")
                if st.form_submit_button("Continuă", type="primary", use_container_width=True):
                    if pin_introdus.strip() == cod_necesar:
                        st.session_state[auth_key] = True
                        st.rerun()
                    else:
                        st.error("❌ Cod de acces incorect.")
            return None

    return operator_sel


def _render_istoric_si_raspunsuri(operator_id: int, firma_id: int) -> None:
    col_h1, col_h2 = st.columns([3.5, 1.2], vertical_alignment="center")
    with col_h1:
        st.markdown("### 📩 Sesizările tale recente & Răspunsuri Birou")
    with col_h2:
        if st.button("🔄 Actualizează", use_container_width=True, key="mod_op_btn_refresh"):
            SesizariOperatoriRepository.get_sesizari_recente.clear()

    sesizari = SesizariOperatoriRepository.get_sesizari_recente(
        operator_id=operator_id,
        firma_id=firma_id,
        limit=10,
    )
    if not sesizari:
        st.caption("Nu ai trimis încă nicio sesizare.")
        return

    for s in sesizari:
        data_txt = str(s.get("data_creare") or "")[:16]
        status_s = str(s.get("status_sesizare") or "Nouă")
        urg_s = str(s.get("grad_urgenta") or "Mediu")
        cod_s = str(s.get("cod_eroare") or "").strip()
        titlu = f"🔧 {s.get('masina_nume')} • {status_s} • Urgență: {urg_s} ({data_txt})"

        with st.expander(titlu, expanded=bool(s.get("raspuns_birou"))):
            if cod_s:
                st.markdown(f"**Cod eroare:** `{cod_s}`")
            st.markdown(f"**Stare raportată:** {s.get('stare_masina')}")
            st.markdown(f"**Manifestare:** {s.get('manifestare')}")
            if str(s.get("cerere_explicatii") or "").strip():
                st.markdown(f"**Întrebarea ta către birou:** {s.get('cerere_explicatii')}")

            raspuns = str(s.get("raspuns_birou") or "").strip()
            if raspuns:
                st.success(f"💬 **Răspuns / Instrucțiuni Birou:**\n\n{raspuns}")
            else:
                st.info("⏳ În așteptarea preluării / răspunsului de la birou.")


def render_portal_operator() -> None:
    st.title("👷 Raportare Stare Mașină")

    operatori_activi = OperatoriRepository.get_operatori_activi()
    operator = _identifica_operator(operatori_activi)
    if operator is None:
        return

    op_id = int(operator["id"])
    firma_id = int(operator["firma_id"])
    firma_nume = str(operator.get("firma_nume") or "").strip()

    st.info(f"🏢 Firmă: **{firma_nume}** • 👷 Operator: **{operator['nume']}**")

    masini_permise = OperatoriRepository.get_masini_permise_operator(op_id)
    if not masini_permise:
        st.warning("⚠️ Nu ai mașini alocate pentru această firmă. Contactează biroul.")
        return

    masini_map_id = {int(m["id"]): m for m in masini_permise}
    masini_map_den = {
        (f"{m['denumire']} ({m['serie']})" if str(m.get("serie") or "").strip() else str(m["denumire"])): m
        for m in masini_permise
    }
    opt_masini = list(masini_map_den.keys())

    qp_masina_id = _extrage_query_int("masina_id")
    key_mas_sel = f"mod_op_masina_{op_id}"
    if qp_masina_id in masini_map_id and key_mas_sel not in st.session_state:
        m_qr = masini_map_id[qp_masina_id]
        lbl_qr = f"{m_qr['denumire']} ({m_qr['serie']})" if str(m_qr.get("serie") or "").strip() else str(m_qr["denumire"])
        if lbl_qr in opt_masini:
            st.session_state[key_mas_sel] = lbl_qr

    if st.session_state.get(key_mas_sel) not in opt_masini:
        st.session_state[key_mas_sel] = opt_masini[0]

    sel_masina_lbl = st.selectbox(
        "🦾 Alege mașina",
        options=opt_masini,
        key=key_mas_sel,
    )
    masina_obj = masini_map_den[sel_masina_lbl]
    masina_id_sel = int(masina_obj["id"])
    stare_curenta_db = str(masina_obj.get("stare_operare") or "Funcțională").strip()

    if stare_curenta_db and stare_curenta_db != "Funcțională":
        c_st1, c_st2 = st.columns([2.6, 1.4], vertical_alignment="center")
        with c_st1:
            st.warning(f"⚠️ Stare curentă înregistrată pentru **{masina_obj['denumire']}**: **{stare_curenta_db}**")
        with c_st2:
            if st.button(
                "✅ Repune mașina în stare activă",
                key=f"btn_activeaza_masina_{masina_id_sel}",
                use_container_width=True,
            ):
                try:
                    SesizariOperatoriRepository.activeaza_masina(
                        masina_id=masina_id_sel,
                        operator_nume=operator["nume"],
                    )
                    st.success(f"✅ Mașina **{masina_obj['denumire']}** a revenit în stare activă (**Funcțională**).")
                except Exception as exc:
                    st.error(f"❌ Eroare la repunerea mașinii în stare activă: {exc}")

    erori_cunoscute = [e.strip() for e in str(masina_obj.get("erori") or "").split(",") if e.strip()]

    with st.form(f"form_sesizare_op_{op_id}", clear_on_submit=True):
        c1, c2 = st.columns(2)
        with c1:
            stare_masina = st.selectbox(
                "Starea mașinii *",
                options=list(OPTIUNI_STARE_MASINA_OP),
                index=0,
            )
        with c2:
            grad_urgenta = st.selectbox(
                "Gradul de urgență *",
                options=list(OPTIUNI_URGENTA_OP),
                index=1,
            )

        if erori_cunoscute:
            ce1, ce2 = st.columns(2)
            with ce1:
                cod_selectat = st.selectbox("Cod eroare din listă (opțional)", options=[""] + erori_cunoscute)
            with ce2:
                cod_scris = st.text_input("Sau scrie cod eroare", placeholder="ex: ALM 414, E05...")
            cod_eroare_final = (cod_scris or cod_selectat).strip()
        else:
            cod_eroare_final = st.text_input(
                "Cod de eroare (dacă există)",
                placeholder="ex: ALM 414, E05, F30002...",
            ).strip()

        manifestare = st.text_area(
            "Manifestarea (ce se întâmplă la mașină) *",
            height=110,
            placeholder="Descrie pe scurt cum se manifestă problema...",
        )

        cerere_explicatii = st.text_area(
            "Solicitare explicații / instrucțiuni (opțional)",
            height=90,
            placeholder="Întreabă ce trebuie să faci cu mașina în situația nou apărută (ex: continuăm lucrul, oprim utilajul, verificăm ceva)...",
        )

        trimite = st.form_submit_button("📤 Trimite către Birou / Mentenanță", type="primary", use_container_width=True)

        if trimite:
            manifestare_curata = str(manifestare or "").strip()
            if not manifestare_curata:
                st.error("⚠️ Te rog să completezi câmpul **Manifestarea**.")
            else:
                try:
                    sid = SesizariOperatoriRepository.insert_sesizare(
                        {
                            "operator_id": op_id,
                            "operator_nume": operator["nume"],
                            "firma_id": firma_id,
                            "firma_nume": firma_nume,
                            "masina_id": masina_id_sel,
                            "masina_nume": str(masina_obj["denumire"]).strip(),
                            "cod_eroare": cod_eroare_final,
                            "manifestare": manifestare_curata,
                            "stare_masina": stare_masina,
                            "grad_urgenta": grad_urgenta,
                            "cerere_explicatii": str(cerere_explicatii or "").strip(),
                        }
                    )
                    st.success(f"✅ Sesizarea #{sid} a fost trimisă cu succes!")
                except Exception as exc:
                    st.error(f"❌ Eroare la salvarea sesizării: {exc}")

    st.markdown("---")
    _render_istoric_si_raspunsuri(operator_id=op_id, firma_id=firma_id)