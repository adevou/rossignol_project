# -*- coding: utf-8 -*-
import base64
import io
import logging

_logger = logging.getLogger(__name__)

FONT_BOLD = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
FONT_REGULAR = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
BRAND_COLOR = '#1a1a4e'
MUTED_COLOR = '#6b7280'
LIGHT_COLOR = '#9ca3af'


def generate_otp_image_base64(code, brand='ROSSIGNOL'):
    """Génère une image PNG fond blanc avec le code OTP centré."""
    from PIL import Image, ImageDraw, ImageFont

    width, height = 640, 360
    image = Image.new('RGB', (width, height), 'white')
    draw = ImageDraw.Draw(image)

    try:
        font_brand = ImageFont.truetype(FONT_BOLD, 30)
        font_label = ImageFont.truetype(FONT_REGULAR, 22)
        font_code = ImageFont.truetype(FONT_BOLD, 84)
        font_hint = ImageFont.truetype(FONT_REGULAR, 18)
    except OSError:
        _logger.warning('Polices DejaVu indisponibles - rendu OTP par défaut')
        font_brand = font_label = font_code = font_hint = ImageFont.load_default()

    draw.rectangle([(24, 24), (width - 24, height - 24)], outline='#e5e7eb', width=2)
    draw.text((width // 2, 58), brand, fill=BRAND_COLOR, font=font_brand, anchor='mm')
    draw.text(
        (width // 2, 98), 'Code de vérification',
        fill=MUTED_COLOR, font=font_label, anchor='mm',
    )

    spaced_code = ' '.join(code)
    draw.text((width // 2, 185), spaced_code, fill=BRAND_COLOR, font=font_code, anchor='mm')

    draw.text(
        (width // 2, 285), 'Valide 10 minutes - ne partagez pas ce code',
        fill=LIGHT_COLOR, font=font_hint, anchor='mm',
    )
    draw.text(
        (width // 2, 315), 'Répondez CODE XXXXXX sur WhatsApp',
        fill=LIGHT_COLOR, font=font_hint, anchor='mm',
    )

    buffer = io.BytesIO()
    image.save(buffer, format='PNG', optimize=True)
    return base64.b64encode(buffer.getvalue()).decode('ascii')