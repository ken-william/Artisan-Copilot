from __future__ import annotations

from pathlib import Path
from typing import Any

from fpdf import FPDF


FONT_REGULAR = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
FONT_BOLD = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")


def _fmt_eur(val: float) -> str:
    return f"{val:,.2f} €".replace(",", " ").replace(".", ",")


class QuotePDF(FPDF):
    def __init__(self, quote_number: str, client_name: str, is_validated: bool):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.quote_number = quote_number
        self.client_name = client_name
        self.is_validated = is_validated
        self.set_auto_page_break(auto=True, margin=18)
        self.use_unicode = FONT_REGULAR.exists() and FONT_BOLD.exists()
        if self.use_unicode:
            self.add_font("DejaVu", "", str(FONT_REGULAR))
            self.add_font("DejaVu", "B", str(FONT_BOLD))
            self.font_family_name = "DejaVu"
        else:
            self.font_family_name = "Helvetica"

    def footer(self):
        self.set_y(-13)
        self.set_draw_color(227, 225, 220)
        self.line(12, self.get_y(), 198, self.get_y())
        self.set_font(self.font_family_name, "", 7)
        self.set_text_color(107, 107, 107)
        self.cell(
            155,
            6,
            "Les Ateliers Michel · ZI La Sablonnière, 49220 Le Lion-d'Angers · 02 41 18 08 63 · Qualibat RGE & Solabaie",
        )
        self.set_font(self.font_family_name, "B", 7.5)
        self.set_text_color(242, 97, 0)
        self.cell(0, 6, f"Page {self.page_no()}/{{nb}}", align="R")


def generate_quote_pdf(quote_data: dict[str, Any]) -> bytes:
    qnum = str(quote_data.get("quote_number", "DEV-BROUILLON"))
    client = str(quote_data.get("client_name", "Client"))
    is_validated = bool(quote_data.get("validated", False))
    pdf = QuotePDF(qnum, client, is_validated)
    pdf.alias_nb_pages()
    fn = pdf.font_family_name

    # ---- PAGE 1: EN-TÊTE + FOURNITURES + MAIN-D'ŒUVRE ----
    pdf.add_page()
    pdf.set_fill_color(34, 34, 33)
    pdf.rect(12, 10, 14, 14, "F")
    pdf.set_xy(12, 13)
    pdf.set_font(fn, "B", 11)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(14, 8, "AM", align="C")

    pdf.set_xy(30, 10)
    pdf.set_font(fn, "B", 13)
    pdf.set_text_color(34, 34, 33)
    pdf.cell(105, 6, "LES ATELIERS MICHEL — Menuiserie depuis 1966")
    pdf.set_xy(30, 16)
    pdf.set_font(fn, "", 8.5)
    pdf.set_text_color(95, 99, 104)
    pdf.cell(105, 5, "Siège : ZI La Sablonnière, 49220 Le Lion-d'Angers · Agence : 30 bd Carnot, 49100 Angers")

    pdf.set_xy(145, 10)
    pdf.set_fill_color(242, 97, 0)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font(fn, "B", 8.5)
    pdf.cell(53, 6, "RGE QUALIBAT · SOLABAIE", align="C", fill=True)
    pdf.set_xy(145, 17)
    pdf.set_text_color(34, 34, 33)
    pdf.set_font(fn, "B", 10)
    pdf.cell(53, 6, f"DEVIS N° {qnum}", align="R")

    if not is_validated:
        pdf.set_xy(12, 27)
        pdf.set_fill_color(254, 243, 199)
        pdf.set_text_color(180, 83, 9)
        pdf.set_font(fn, "B", 8.5)
        pdf.cell(186, 7, "BROUILLON NON VALIDÉ — En attente de validation explicite par Bruno avant envoi client", fill=True, align="C")
        pdf.ln(9)
    else:
        pdf.ln(18)

    pdf.set_font(fn, "B", 10)
    pdf.set_text_color(34, 34, 33)
    pdf.cell(95, 6, f"Client : {client}")
    pdf.set_font(fn, "", 9)
    pdf.cell(91, 6, f"Lieu d'exécution : {quote_data.get('city', 'Angers')}", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(fn, "", 8.5)
    pdf.set_text_color(95, 99, 104)
    pdf.cell(186, 5, f"Équipe : {quote_data.get('nb_poseurs', 2)} poseurs · Durée estimée : {quote_data.get('nb_jours', 1)} jour(s) ({quote_data.get('total_hours', 0)} h)", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # Table header: Fournitures
    pdf.set_fill_color(34, 34, 33)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font(fn, "B", 8.5)
    pdf.cell(88, 7, " 1 · FOURNITURES & MENUISERIES", fill=True)
    pdf.cell(26, 7, "Cotes", fill=True, align="C")
    pdf.cell(14, 7, "Qté", fill=True, align="R")
    pdf.cell(24, 7, "PU HT", fill=True, align="R")
    pdf.cell(20, 7, "Total HT", fill=True, align="R")
    pdf.cell(14, 7, "TVA", fill=True, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.set_text_color(32, 33, 36)
    for ln in quote_data.get("lines", []):
        pdf.set_font(fn, "B", 8.5)
        pdf.cell(88, 5.5, f" {str(ln.get('designation', ''))[:52]}")
        pdf.set_font(fn, "", 8)
        pdf.cell(26, 5.5, str(ln.get("dimensions", ""))[:16], align="C")
        pdf.cell(14, 5.5, str(ln.get("quantity", 1)), align="R")
        pdf.cell(24, 5.5, _fmt_eur(float(ln.get("unit_sale_ht", 0))), align="R")
        pdf.cell(20, 5.5, _fmt_eur(float(ln.get("line_sale_ht", 0))), align="R")
        pdf.cell(14, 5.5, f"{float(ln.get('tva_rate', 20)):.1f}%", align="R", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(fn, "", 7.5)
        pdf.set_text_color(107, 107, 107)
        pdf.cell(186, 4.5, f"   Réf. {ln.get('ref_product') or 'Sur-mesure'} · {ln.get('supplier', '')} · Règle {ln.get('rule_code', '')}", new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(32, 33, 36)

    pdf.ln(3)
    # Main d'oeuvre & Frais
    pdf.set_fill_color(241, 243, 244)
    pdf.set_text_color(34, 34, 33)
    pdf.set_font(fn, "B", 8.5)
    pdf.cell(186, 7, " 2 · MAIN-D'ŒUVRE & FRAIS ANNEXES", fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(fn, "", 8.5)
    for label, amount in [
        (f"Pose DTU 36.5 ({quote_data.get('pose_hours', 0)} h) & Dépose ({quote_data.get('depose_hours', 0)} h)", float(quote_data.get("labor_ht", 0))),
        (str(quote_data.get("travel_rule_label", "Déplacement")), float(quote_data.get("travel_ht", 0))),
        ("Restauration équipe (2 €/h/poseur) + Surcharge énergétique (3,5 %) + Équipement", float(quote_data.get("meals_ht", 0)) + float(quote_data.get("energy_ht", 0)) + float(quote_data.get("equipment_ht", 0))),
    ]:
        pdf.cell(152, 6, f" {label[:84]}")
        pdf.cell(34, 6, _fmt_eur(amount), align="R", new_x="LMARGIN", new_y="NEXT")

    # ---- PAGE 2: RÉCAPITULATIF MULTI-TVA & CONDITIONS ----
    pdf.add_page()
    pdf.set_font(fn, "B", 13)
    pdf.set_text_color(34, 34, 33)
    pdf.cell(186, 8, f"DEVIS N° {qnum} — Récapitulatif financier & conditions", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    pdf.set_fill_color(247, 246, 242)
    pdf.set_font(fn, "B", 9.5)
    for lbl, val in [
        ("Total Fournitures HT", _fmt_eur(float(quote_data.get("supplies_ht", 0)))),
        ("Total Main-d'œuvre HT", _fmt_eur(float(quote_data.get("labor_ht", 0)))),
        ("Déplacement & Frais annexes HT", _fmt_eur(float(quote_data.get("travel_ht", 0)) + float(quote_data.get("meals_ht", 0)) + float(quote_data.get("energy_ht", 0)) + float(quote_data.get("equipment_ht", 0)))),
        ("TOTAL HT", _fmt_eur(float(quote_data.get("total_ht", 0)))),
    ]:
        pdf.cell(130, 7, f" {lbl}", fill=True)
        pdf.cell(56, 7, val, fill=True, align="R", new_x="LMARGIN", new_y="NEXT")

    for bucket in quote_data.get("tva_buckets", []):
        pdf.set_font(fn, "", 9)
        pdf.cell(130, 6.5, f"   TVA {float(bucket['tva_rate']):.1f} % (sur base HT {_fmt_eur(float(bucket['base_ht']))})")
        pdf.cell(56, 6.5, _fmt_eur(float(bucket["tva_amount"])), align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.set_fill_color(34, 34, 33)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font(fn, "B", 11)
    pdf.cell(130, 9, " TOTAL TTC", fill=True)
    pdf.cell(56, 9, _fmt_eur(float(quote_data.get("total_ttc", 0))), fill=True, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(4)
    pdf.set_text_color(32, 33, 36)
    pdf.set_font(fn, "B", 9.5)
    pdf.cell(186, 6, f"Conditions de règlement : Acompte 30 % à la commande ({_fmt_eur(float(quote_data.get('acompte_30_ttc', 0)))}), solde à réception.", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.set_font(fn, "B", 9)
    pdf.cell(186, 6, "Périmètre inclus / exclu :", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(fn, "", 8.5)
    pdf.multi_cell(
        186,
        5,
        "• COMPRIS : Fourniture et pose selon DTU 36.5, dépose et évacuation filière REP PMCB, calfeutrement, réglages et nettoyage.\n"
        "• NON COMPRIS : Raccordements électriques/plomberie/domotique, reprises peinture/plâtrerie/maçonnerie, démarches d'urbanisme.\n"
        "• GARANTIES : Parfait achèvement (1 an), biennale (2 ans), décennale (10 ans).",
    )

    # ---- PAGE 3: ATTESTATION TVA 5,5 % & BON POUR ACCORD ----
    pdf.add_page()
    pdf.set_font(fn, "B", 13)
    pdf.set_text_color(34, 34, 33)
    pdf.cell(186, 8, f"DEVIS N° {qnum} — Attestations & Acceptation", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    pdf.set_font(fn, "B", 9.5)
    pdf.cell(186, 6, "1. Conservation des pièces remplacées (Arrêté du 24 janvier 2017) :", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(fn, "", 8.5)
    pdf.cell(186, 6, "Souhaitez-vous conserver les menuiseries remplacées ?   [  ] OUI   [  ] NON", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    pdf.set_font(fn, "B", 9.5)
    pdf.cell(186, 6, "2. Attestation simplifiée pour application du taux réduit de TVA (Art. 278-0 bis A du CGI) :", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(fn, "", 8.5)
    pdf.multi_cell(
        186,
        5,
        "Je soussigné(e) .........................................., certifie que les travaux portent sur des locaux à usage "
        "d'habitation achevés depuis plus de 2 ans, n'ont pas concouru à la production d'un immeuble neuf, et remplissent "
        "les critères de performance énergétique RGE. Document à conserver 5 ans.",
    )
    pdf.ln(6)

    pdf.set_draw_color(242, 97, 0)
    pdf.set_line_width(0.6)
    pdf.rect(12, pdf.get_y(), 186, 32)
    y_box = pdf.get_y() + 3
    pdf.set_xy(16, y_box)
    pdf.set_font(fn, "B", 10)
    pdf.set_text_color(242, 97, 0)
    pdf.cell(178, 6, "BON POUR ACCORD — Mention manuscrite « Lu et approuvé, bon pour accord »", new_x="LMARGIN", new_y="NEXT")
    pdf.set_xy(16, y_box + 10)
    pdf.set_text_color(32, 33, 36)
    pdf.set_font(fn, "", 9)
    pdf.cell(90, 6, "Fait à ........................................, le ....../....../2026")
    pdf.cell(88, 6, "Signature du client :", align="R")

    pdf.set_y(y_box + 38)
    pdf.set_font(fn, "", 8)
    pdf.set_text_color(95, 99, 104)
    pdf.multi_cell(
        186,
        4.5,
        "Droit de rétractation (contrats conclus hors établissement, art. L221-18 Code de la consommation) : "
        "14 jours à compter de la signature en écrivant à Les Ateliers Michel, ZI La Sablonnière, 49220 Le Lion-d'Angers "
        "ou contact@lesateliersmichel.fr.",
    )

    return bytes(pdf.output())
