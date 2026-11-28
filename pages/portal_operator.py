# -----------------------------------------
# ---- ModOpApp/pages/portal_operator.py
# -----------------------------------------

import streamlit as st
import streamlit.components.v1 as components

from repositories.operatori_repository import (
    OPTIUNI_STARE_MASINA_OP,
    OPTIUNI_URGENTA_OP,
    OperatoriRepository,
    SesizariOperatoriRepository,
)

STORAGE_KEY_OP_ID = "nexind_mod_op_id"


def _extrage_query_str(cheie: str) -> str:
    val = st.query_params.get(cheie)
    return str(val).strip() if val is not None else ""


def _extrage_query_int(cheie: str) -> int | None:
    txt = _extrage_query_str(cheie)
    if not txt:
        return None
    try:
        return int(txt)
    except (ValueError, TypeError):
        return None


def _injecteaza_sync_local_storage(op_id_curent: int | None, reset_storage: bool = False) -> None:
    """Sincronizează operator_id cu localStorage-ul telefonului/browserului."""
    if reset_storage:
        js_action = f"""
            window.parent.localStorage.removeItem('{STORAGE_KEY_OP_ID}');
            const url = new URL(window.parent.location.href);
            url.searchParams.delete('op');
            window.parent.history.replaceState({{}}, '', url.toString());
        """
    elif op_id_curent is not None:
        js_action = f"""
            window.parent.localStorage.setItem('{STORAGE_KEY_OP_ID}', '{int(op_id_curent)}');
            const url = new URL(window.parent.location.href);
            if (url.searchParams.get('op') !== '{int(op_id_curent)}') {{
                url.searchParams.set('op', '{int(op_id_curent)}');
                window.parent.history.replaceState({{}}, '', url.toString());
            }}
        """
    else:
        js_action = f"""
            const savedId = window.parent.localStorage.getItem('{STORAGE_KEY_OP_ID}');
            const url = new URL(window.parent.location.href);
            if (savedId && !url.searchParams.get('op')) {{
                url.searchParams.set('op', savedId);
                window.parent.location.replace(url.toString());
            }}
        """

    components.html(
        f"""
        <script>
        (function() {{
            try {{
                {js_action}
            }} catch (e) {{
                console.warn("ModOpApp storage sync:", e);
            }}
        }})();
        </script>
        """,
        height=0,
        width=0,
    )


def _normalizeaza_telefon(tel: str) -> str:
    return "".join(ch for ch in str(tel or "") if ch.isdigit())


def _identifica_operator_direct(operatori_activi: list[dict]) -> dict | None:
    if not operatori_activi:
        st.warning("⚠️ Nu există operatori activi definiți în sistem. Contactează biroul pentru configurare.")
        return None

    op_map_id = {int(op["id"]): op for op in operatori_activi}

    # 1. Verificăm dacă avem deja în sesiune sau în URL (?op=ID)
    op_id_sesiune = st.session_state.get("mod_op_locked_id")
    qp_op_id = _extrage_query_int("op")

    op_gasit = None
    if qp_op_id in op_map_id:
        op_gasit = op_map_id[qp_op_id]
    elif op_id_sesiune in op_map_id:
        op_gasit = op_map_id[op_id_sesiune]

    # 2. Dacă nu avem încă ?op=ID în URL, încercăm restaurarea automată din localStorage
    if op_gasit is None and not st.session_state.get("_mod_op_ls_checked", False):
        st.session_state["_mod_op_ls_checked"] = True
        _injecteaza_sync_local_storage(None, reset_storage=False)

    # 3. Dacă operatorul este identificat (din link personal sau din memoria telefonului)
    if op_gasit is not None:
        cod_necesar = str(op_gasit.get("cod_acces") or "").strip()
        auth_key = f"mod_op_auth_{op_gasit['id']}"
        if cod_necesar and not st.session_state.get(auth_key, False):
            st.info(f"👤 Bun venit, **{op_gasit['nume']}** ({op_gasit['firma_nume']})")
            with st.form(f"form_pin_op_{op_gasit['id']}"):
                pin_introdus = st.text_input("🔑 Introdu codul tău PIN", type="password")
                if st.form_submit_button("Intră în cont", type="primary", use_container_width=True):
                    if pin_introdus.strip() == cod_necesar:
                        st.session_state[auth_key] = True
                        st.session_state["mod_op_locked_id"] = int(op_gasit["id"])
                        st.rerun()
                    else:
                        st.error("❌ Cod PIN incorect.")
            return None

        st.session_state["mod_op_locked_id"] = int(op_gasit["id"])
        _injecteaza_sync_local_storage(int(op_gasit["id"]), reset_storage=False)
        return op_gasit

    # 4. Dispozitiv complet nou (fără link ?op=ID și fără date salvate în telefon):
    # Operatorul își introduce o singură dată numărul de telefon (nu vede lista cu ceilalți operatori)
    st.info("📱 Introdu **numărul tău de telefon** (înregistrat la birou) pentru conectare automată pe acest dispozitiv.")
    with st.form("form_login_telefon_operator"):
        tel_input = st.text_input(
            "📞 Număr de telefon",
            placeholder="ex: 0722123456",
        )
        pin_input = st.text_input(
            "🔑 Cod PIN (doar dacă ai primit unul de la birou)",
            type="password",
        )
        conecteaza = st.form_submit_button("Conectează-mă", type="primary", use_container_width=True)

        if conecteaza:
            tel_curat = _normalizeaza_telefon(tel_input)
            if len(tel_curat) < 6:
                st.error("⚠️ Introdu un număr de telefon valid.")
                return None

            potriviri = [
                op for op in operatori_activi
                if _normalizeaza_telefon(op.get("telefon")) == tel_curat
            ]
            if not potriviri:
                st.error("❌ Numărul de telefon nu este asociat niciunui operator activ. Verifică cu biroul.")
                return None

            op_ales = potriviri[0]
            cod_necesar = str(op_ales.get("cod_acces") or "").strip()
            if cod_necesar and pin_input.strip() != cod_necesar:
                st.error("❌ Codul PIN este incorect.")
                return None

            st.session_state[f"mod_op_auth_{op_ales['id']}"] = True
            st.session_state["mod_op_locked_id"] = int(op_ales["id"])
            st.query_params["op"] = str(op_ales["id"])
            _injecteaza_sync_local_storage(int(op_ales["id"]), reset_storage=False)
            st.rerun()

    return None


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
    operator = _identifica_operator_direct(operatori_activi)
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

    st.markdown("---")
    if st.button("🔄 Schimbă operatorul pe acest dispozitiv", key="mod_op_btn_schimba_cont"):
        st.session_state.pop("mod_op_locked_id", None)
        st.session_state.pop(f"mod_op_auth_{op_id}", None)
        st.session_state["_mod_op_ls_checked"] = True
        if "op" in st.query_params:
            del st.query_params["op"]
        _injecteaza_sync_local_storage(None, reset_storage=True)
        st.rerun()