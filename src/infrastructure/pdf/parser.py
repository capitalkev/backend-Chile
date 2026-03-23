"""
Implementación del parser de PDFs de facturas chilenas.
Utiliza PyMuPDF + zxingcpp para código de barras PDF417.
Fallback a PyPDF2 para extracción de texto.
"""

import fitz  # PyMuPDF
import zxingcpp
from lxml import etree
from PIL import Image
import numpy as np
from io import BytesIO
from typing import Optional, List
import PyPDF2
import re
import logging

from src.domain.interfaces import PDFParserInterface
from src.domain.models import FacturaInfo
from src.infrastructure.pdf.utils import clean_amount, normalize_date, get_first_match

logger = logging.getLogger(__name__)


class ChileanPDFParser(PDFParserInterface):
    """
    Implementación concreta del parser de facturas chilenas en PDF.

    Estrategia de extracción:
    1. Intenta leer código de barras PDF417 (Timbre Electrónico)
    2. Si falla, parsea el texto extraído del PDF
    """

    def __init__(self, dpi: int = 300):
        """
        Args:
            dpi: Resolución para renderizar páginas al buscar código de barras
        """
        self.dpi = dpi

    def extraer_info_factura(self, pdf_path: str) -> Optional[FacturaInfo]:
        """Implementa PDFParserInterface.extraer_info_factura"""
        info = self._extraer_desde_barcode(pdf_path)
        if info:
            return info

        info = self._extraer_desde_texto(pdf_path)
        return info

    def extraer_rut_receptor(self, pdf_path: str) -> Optional[str]:
        """Implementa PDFParserInterface.extraer_rut_receptor"""
        info = self.extraer_info_factura(pdf_path)
        if info and info.receptor_rut:
            return self._normalizar_rut(info.receptor_rut)
        return None

    def _extraer_desde_barcode(self, pdf_path: str) -> Optional[FacturaInfo]:
        """Extrae datos desde el código PDF417"""
        try:
            with fitz.open(pdf_path) as doc:
                for page in doc:
                    img = self._render_fullpage(page)
                    payloads = self._decode_pdf417(img)

                    if payloads:
                        info = self._parse_ted_payload(payloads[0])
                        if info:
                            return info
        except Exception as e:
            logger.warning(f"No se pudo leer código de barras en {pdf_path}: {e}")

        return None

    def _extraer_desde_texto(self, pdf_path: str) -> Optional[FacturaInfo]:
        """Extrae datos parseando el texto del PDF"""
        try:
            text_content = ""
            with open(pdf_path, "rb") as pdf_file:
                pdf_reader = PyPDF2.PdfReader(pdf_file)
                for page in pdf_reader.pages:
                    text_content += page.extract_text() or ""

            if text_content:
                info = self._parse_text_payload(text_content)
                return info
        except Exception as e:
            logger.warning(f"No se pudo extraer texto de {pdf_path}: {e}")

        return None

    def _render_fullpage(self, page: fitz.Page) -> Image.Image:
        """Convierte una página de PDF a imagen"""
        mat = fitz.Matrix(self.dpi / 72, self.dpi / 72)
        pix = page.get_pixmap(matrix=mat, alpha=False)
        return Image.open(BytesIO(pix.tobytes("png")))

    def _decode_pdf417(self, img: Image.Image) -> List[str]:
        """Decodifica código de barras PDF417"""
        payloads = []
        img_gray = img.convert("L")
        arr_gray = np.array(img_gray)

        results = zxingcpp.read_barcodes(
            arr_gray, formats=zxingcpp.BarcodeFormat.PDF417, try_rotate=True
        )

        for r in results:
            if r.valid and r.text:
                payloads.append(r.text)

        return list(set(payloads))

    def _parse_ted_payload(self, payload_xml: str) -> Optional[FacturaInfo]:
        """Convierte XML del Timbre Electrónico a FacturaInfo"""
        try:
            root = etree.fromstring(payload_xml.encode("utf-8"))
            dd_node = root.find(".//DD")
            if dd_node is None:
                return None

            def _text(el, tag):
                node = el.find(tag)
                return node.text.strip() if node is not None and node.text else None

            td = _text(dd_node, "TD")
            folio = _text(dd_node, "F")
            fecha_emision = _text(dd_node, "FE")
            monto_total = _text(dd_node, "MNT")
            rut_emisor = _text(dd_node, "RE")
            rut_receptor = _text(dd_node, "RR")
            razon_social_receptor = _text(dd_node, "RSR")
            caf_node = dd_node.find("CAF/DA")
            razon_social_emisor = (
                _text(caf_node, "RS") if caf_node is not None else "No encontrada"
            )

            return FacturaInfo(
                tipo_dte=td,
                folio=int(folio) if folio and folio.isdigit() else None,
                fecha_emision=fecha_emision,
                monto_total=int(monto_total)
                if monto_total and monto_total.isdigit()
                else None,
                emisor_rut=rut_emisor,
                emisor_razon_social=razon_social_emisor,
                receptor_rut=rut_receptor,
                receptor_razon_social=razon_social_receptor,
                source="barcode",
            )
        except Exception as e:
            logger.error(f"Error al parsear TED XML: {e}")
            return None

    def _parse_text_payload(self, text: str) -> Optional[FacturaInfo]:
        """Parsea texto extraído para obtener FacturaInfo"""
        try:
            ruts = re.findall(r"R\.?U\.?T\.?[:\s\n]+([\d\.]{8,12}-[\dkK])", text)
            rut_emisor = (
                ruts[0]
                if len(ruts) > 0
                else get_first_match(r"RUT\.:\s*([\d\.]{8,12}-[\dkK])", text)
            )
            rut_receptor = (
                ruts[1]
                if len(ruts) > 1
                else get_first_match(
                    r"Señor\(es\).*?RUT\s*([\d\.]{8,12}-[\dkK])", text, re.DOTALL
                )
            )

            razon_social_receptor = get_first_match(
                r"Señor\s?\(es\)\s*\n(.*?)\n", text
            ) or get_first_match(r"Señor\(es\)(.*?)\s*RUT", text.replace("\n", " "))

            razon_social_emisor = None
            first_line = text.split("\n")[0].strip()
            if not re.match(r"R\.?U\.?T", first_line, re.IGNORECASE):
                razon_social_emisor = first_line

            if not razon_social_emisor:
                emisor_block_match = re.search(
                    r"Fecha\s+de\s+Vencimiento.*?\n(.*?)\n", text, re.DOTALL
                )
                if emisor_block_match:
                    candidate = emisor_block_match.group(1).strip()
                    if not re.match(r"\d{2}-\d{2}-\d{4}", candidate):
                        razon_social_emisor = candidate

            tipo_dte = (
                "34"
                if "FACTURA EXENTA" in text.upper()
                else "33"
                if "FACTURA ELECTRÓNICA" in text.upper()
                else None
            )
            folio = get_first_match(
                r"(?:Folio N°|Nº)\s*(\d+)", text
            ) or get_first_match(
                r"(?:FACTURA ELECTRÓNICA)\s*Nº\s*(\d+)", text, re.IGNORECASE
            )

            fecha_emision_raw = get_first_match(
                r"Fecha Emisión\s*(\d{1,2} de \w+ de \d{4})", text
            ) or get_first_match(r"Fecha Documento\s*(\d{1,2}-\d{1,2}-\d{4})", text)

            monto_total_matches = re.findall(
                r"(?:Monto Total|Total)\s*\$?\s*([\d\.,]+)", text
            )
            monto_total = monto_total_matches[-1] if monto_total_matches else None


            if not all([folio, monto_total]):
                return None

            return FacturaInfo(
                tipo_dte=tipo_dte,
                folio=int(folio) if folio else None,
                fecha_emision=normalize_date(fecha_emision_raw),
                monto_total=clean_amount(monto_total),
                emisor_rut=rut_emisor,
                emisor_razon_social=razon_social_emisor,
                receptor_rut=rut_receptor,
                receptor_razon_social=razon_social_receptor,
                source="text_extraction",
            )
        except Exception as e:
            logger.error(f"Error al parsear el contenido del texto: {e}")
            return None

    @staticmethod
    def _normalizar_rut(rut: str) -> str:
        """Normaliza RUT: sin puntos, con guión, uppercase"""
        rut_limpio = rut.replace(".", "").strip().upper()
        return rut_limpio
