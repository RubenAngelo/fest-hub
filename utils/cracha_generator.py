import os
from io import BytesIO

from flask import current_app
from PIL import Image, ImageDraw, ImageFont, ImageOps
import qrcode


TEMPLATES = {
    "cliente": "myeventhub_cracha_cliente.png",
    "funcionario": "myeventhub_cracha_funcionario.png",
    "vip": "myeventhub_cracha_vip.png",
}

# Mapeamento de valores antigos/alternativos para o tipo do crachá
TIPO_NORMALIZE = {
    "normal": "cliente",
    "black": "vip",
}


def _normalize_tipo(tipo: str | None) -> str:
    """Retorna um dos: cliente, vip, funcionario."""
    if not tipo:
        return "cliente"
    t = (tipo or "").strip().lower()
    return TIPO_NORMALIZE.get(t, t) if t in ("cliente", "vip", "funcionario") else TIPO_NORMALIZE.get(t, "cliente")


def _text_size(draw: ImageDraw.ImageDraw, text: str, font=None) -> tuple[int, int]:
    """Retorna (largura, altura) do texto. Compatível com Pillow 10+ (textsize foi removido)."""
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    """Quebra o texto em linhas que cabem em max_width (quebra por palavras)."""
    words = text.strip().split()
    if not words:
        return []
    lines = []
    current = []
    current_w = 0
    space_w, _ = _text_size(draw, " ", font=font)
    for word in words:
        w, _ = _text_size(draw, word, font=font)
        if current and current_w + space_w + w > max_width:
            lines.append(" ".join(current))
            current = [word]
            current_w = w
        else:
            current.append(word)
            current_w = current_w + (space_w if current else 0) + w
    if current:
        lines.append(" ".join(current))
    return lines


def _draw_text_outline(draw, xy, text: str, font, fill, outline, outline_width: int = 1):
    """Desenha texto com contorno para não sumir no fundo."""
    x, y = xy
    for dx in range(-outline_width, outline_width + 1):
        for dy in range(-outline_width, outline_width + 1):
            if dx != 0 or dy != 0:
                draw.text((x + dx, y + dy), text, fill=outline, font=font)
    draw.text((x, y), text, fill=fill, font=font)


# Caminhos de fonte: primeiro o do projeto; depois fontes comuns do sistema (evita letra minúscula)
def _load_font(size: int):
    """Carrega fonte TrueType no tamanho dado. Tenta projeto e depois sistema."""
    root = getattr(current_app, "root_path", None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    paths = [
        os.path.join(root, "static", "fonts", "Inter-SemiBold.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
        "C:\\Windows\\Fonts\\arialbd.ttf",
        "C:\\Windows\\Fonts\\Arial.ttf",
    ]
    for path in paths:
        if path and os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _load_template(tipo_cracha: str) -> Image.Image:
    """Carrega o template base do crachá conforme o tipo. Crachá em pé (retrato: 53.98mm x 85.6mm)."""
    tipo = _normalize_tipo(tipo_cracha)
    filename = TEMPLATES.get(tipo, TEMPLATES["cliente"])
    path = os.path.join(current_app.root_path, "crachas", filename)
    if os.path.exists(path):
        img = Image.open(path).convert("RGBA")
        # Padrão é retrato (em pé). Se o template estiver deitado (paisagem), rotacionar -90°.
        if img.width > img.height:
            img = img.transpose(Image.Transpose.ROTATE_270)
        return img

    # Fallback: template simples em retrato (53.98mm x 85.6mm @ 300 DPI = 638 x 1011 px)
    w, h = 638, 1011
    colors = {
        "cliente": (30, 64, 175, 255),       # azul
        "funcionario": (17, 24, 39, 255),    # grafite
        "vip": (161, 98, 7, 255),            # dourado
    }
    bg = colors.get(_normalize_tipo(tipo_cracha), colors["cliente"])
    img = Image.new("RGBA", (w, h), bg)

    draw = ImageDraw.Draw(img)
    # Faixa clara para melhorar legibilidade do QR no verso (sem moldura/contorno)
    draw.rounded_rectangle(
        [int(w * 0.06), int(h * 0.12), int(w * 0.94), int(h * 0.88)],
        radius=int(min(w, h) * 0.04),
        fill=(255, 255, 255, 35),
    )

    # Marca discreta MyEventHub
    try:
        font = ImageFont.load_default()
        draw.text((int(w * 0.06), int(h * 0.05)), "MyEventHub", fill=(255, 255, 255, 220), font=font)
    except Exception:
        pass

    return img


def _load_event_logo(evento) -> Image.Image | None:
    """Carrega o logo do evento (ou padrão MyEventHub)."""
    if getattr(evento, "logo_path", None):
        logo_path = os.path.join(current_app.root_path, "static", evento.logo_path)
    else:
        logo_path = os.path.join(
            current_app.root_path, "logos", "myeventhub_logo_branco.png"
        )

    if not os.path.exists(logo_path):
        return None

    return Image.open(logo_path).convert("RGBA")


def _load_myeventhub_logo() -> Image.Image | None:
    """Carrega o logo MyEventHub (branco, para fundos escuros)."""
    root = getattr(current_app, "root_path", None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    logo_path = os.path.join(root, "logos", "myeventhub_logo_branco.png")
    if not os.path.exists(logo_path):
        return None
    return Image.open(logo_path).convert("RGBA")


def _paste_logo_rounded(base: Image.Image, logo: Image.Image, x0: int, y0: int, box_w: int, box_h: int, radius: int):
    """Cola a logo dentro de uma área com bordas arredondadas (cropada no modal), sem moldura."""
    # Redimensionar logo para preencher a caixa (crop center)
    r = max(box_w / logo.width, box_h / logo.height)
    new_w = max(box_w, int(logo.width * r))
    new_h = max(box_h, int(logo.height * r))
    logo_resized = logo.resize((new_w, new_h), Image.LANCZOS)
    # Crop central para exatamente box_w x box_h
    left = (new_w - box_w) // 2
    top = (new_h - box_h) // 2
    logo_crop = logo_resized.crop((left, top, left + box_w, top + box_h))
    # Máscara com bordas arredondadas
    mask = Image.new("L", (box_w, box_h), 0)
    draw_m = ImageDraw.Draw(mask)
    draw_m.rounded_rectangle([0, 0, box_w, box_h], radius=radius, fill=255)
    base.paste(logo_crop, (x0, y0), mask)


def gerar_frente_cracha(cliente, evento) -> Image.Image:
    """Gera imagem da frente do crachá (logo em modal arredondado, nome do evento acima da área Nome, balão Nome)."""
    tipo = _normalize_tipo(
        getattr(cliente, "tipo_cracha", None) or getattr(cliente, "tipo", None)
    )
    base = _load_template(tipo)
    draw = ImageDraw.Draw(base)
    w, h = base.size

    # Funcionário: fundo claro → textos em preto
    is_funcionario = tipo == "funcionario"
    cor_texto = (0, 0, 0) if is_funcionario else (255, 255, 255)

    # Logo em “modal” com bordas arredondadas (sem moldura), cropada ao retângulo
    logo = _load_event_logo(evento)
    if logo:
        box_h = int(h * 0.14)
        box_w = int(w * 0.32)
        radius = int(min(box_w, box_h) * 0.2)
        logo_x = (w - box_w) // 2
        logo_y = int(h * 0.05)
        _paste_logo_rounded(base, logo, logo_x, logo_y, box_w, box_h, radius)

    # Balão do nome: área branca com label "Nome" para escrita manual
    nome_impresso = getattr(cliente, "nome_no_cracha", None)
    if not nome_impresso and getattr(cliente, "nome", None):
        nome_impresso = getattr(cliente, "nome")

    balao_x0 = int(w * 0.08)
    balao_x1 = int(w * 0.92)
    balao_y0 = int(h * 0.62)
    balao_y1 = int(h * 0.92)
    radius_bal = int(min(w, h) * 0.03)
    draw.rounded_rectangle(
        [balao_x0, balao_y0, balao_x1, balao_y1],
        radius=radius_bal,
        fill=(255, 255, 255, 255),
        outline=(200, 200, 200, 255) if is_funcionario else (255, 255, 255, 180),
        width=max(1, int(min(w, h) * 0.003)),
    )

    # Nome do evento: logo acima da área branca do nome (perto da área da pessoa)
    nome_evento = getattr(evento, "nome", None)
    if nome_evento:
        n_caracteres = len(nome_evento.strip())
        if n_caracteres <= 15:
            fator = 1.0
        elif n_caracteres <= 25:
            fator = 0.88
        elif n_caracteres <= 40:
            fator = 0.75
        else:
            fator = max(0.55, 1.0 - n_caracteres * 0.012)
        size_evt = max(int(h * 0.058 * fator), 20)
        font_evt = _load_font(size_evt)
        max_largura = int(w * 0.84)
        linhas_evt = _wrap_text(draw, nome_evento, font_evt, max_largura)
        if linhas_evt:
            _, linha_h = _text_size(draw, "Ay", font=font_evt)
            espaco_linha = int(linha_h * 0.25)
            contorno_cor = (0, 0, 0) if cor_texto == (255, 255, 255) else (255, 255, 255)
            espessura_contorno = max(1, min(2, size_evt // 18))
            # Posição: logo acima da área branca (termina antes de balao_y0)
            bloco_evt_h = len(linhas_evt) * (linha_h + espaco_linha) - espaco_linha
            y_evt = balao_y0 - bloco_evt_h - int(h * 0.04)
            for i, linha in enumerate(linhas_evt):
                lw, _ = _text_size(draw, linha, font=font_evt)
                x_evt = (w - lw) // 2
                _draw_text_outline(
                    draw,
                    (x_evt, y_evt + i * (linha_h + espaco_linha)),
                    linha,
                    font_evt,
                    fill=cor_texto,
                    outline=contorno_cor,
                    outline_width=espessura_contorno,
                )
    # Label "Nome" e nome da pessoa: nome com letra bem menor e quebra de linha
    size_label = max(int(h * 0.05), 24)
    size_nome = max(int(h * 0.055), 22)
    font_label = _load_font(size_label)
    font_nome = _load_font(size_nome)

    label_nome = "Nome"
    lw, lh = _text_size(draw, label_nome, font=font_label)
    label_x = balao_x0 + (balao_x1 - balao_x0 - lw) // 2
    label_y = balao_y0 + int((balao_y1 - balao_y0) * 0.08)
    draw.text((label_x, label_y), label_nome, fill=(100, 100, 100), font=font_label)

    if nome_impresso:
        # Nome com letra menor e quebra de linha
        max_largura_nome = int((balao_x1 - balao_x0) * 0.92)
        linhas_nome = _wrap_text(draw, nome_impresso, font_nome, max_largura_nome)
        if linhas_nome:
            _, linha_h_nome = _text_size(draw, "Ay", font=font_nome)
            espaco_nome = int(linha_h_nome * 0.2)
            bloco_h_nome = len(linhas_nome) * (linha_h_nome + espaco_nome) - espaco_nome
            y_nome_base = balao_y0 + int((balao_y1 - balao_y0) * 0.42) - bloco_h_nome // 2
            for i, linha in enumerate(linhas_nome):
                lw, _ = _text_size(draw, linha, font=font_nome)
                x_nome = balao_x0 + (balao_x1 - balao_x0 - lw) // 2
                y_nome = y_nome_base + i * (linha_h_nome + espaco_nome)
                draw.text((x_nome, y_nome), linha, fill=(0, 0, 0), font=font_nome)
    # Se não tiver nome, o balão fica em branco para preenchimento manual

    base = _resize_to_cracha_padrao(base)
    return base


def gerar_verso_cracha(cliente) -> Image.Image:
    """Gera imagem do verso do crachá (QR code centralizado)."""
    tipo = _normalize_tipo(
        getattr(cliente, "tipo_cracha", None) or getattr(cliente, "tipo", None)
    )
    base = _load_template(tipo)
    w, h = base.size
    draw = ImageDraw.Draw(base)

    qr = qrcode.QRCode(box_size=10, border=4)
    qr.add_data(cliente.qr_code_id)
    qr.make(fit=True)
    img_qr = qr.make_image(fill_color="black", back_color="white").convert("RGBA")

    target_size = int(min(w, h) * 0.55)
    img_qr = img_qr.resize((target_size, target_size), Image.LANCZOS)

    x = (w - target_size) // 2
    y = (h - target_size) // 2
    base.paste(img_qr, (x, y), img_qr)

    # Logo MyEventHub no rodapé (em vez do nome em texto)
    logo_meh = _load_myeventhub_logo()
    if logo_meh:
        logo_h = int(h * 0.08)
        logo_w = int(logo_meh.width * (logo_h / logo_meh.height))
        if logo_w > w * 0.5:
            logo_w = int(w * 0.5)
            logo_h = int(logo_meh.height * (logo_w / logo_meh.width))
        logo_meh = logo_meh.resize((logo_w, logo_h), Image.LANCZOS)
        lx = (w - logo_w) // 2
        ly = int(h * 0.88)
        base.paste(logo_meh, (lx, ly), logo_meh)

    base = _resize_to_cracha_padrao(base)
    return base


def image_to_bytes(img: Image.Image, format: str = "PNG") -> BytesIO:
    """Converte uma imagem PIL em BytesIO para envio via Flask."""
    buf = BytesIO()
    img.save(buf, format=format)
    buf.seek(0)
    return buf


# A4 em 300 DPI (px) — padrão internacional
A4_W, A4_H = 2480, 3508

# Tamanho padrão do crachá em pé / retrato (CR80: 53.98mm x 85.6mm @ 300 DPI). Todos os crachás usam esse tamanho.
CRACHA_W, CRACHA_H = 638, 1011


def _rgba_to_rgb_white(img: Image.Image) -> Image.Image:
    """Composita RGBA sobre fundo branco. Evita cantos pretos na impressão quando o PNG tem bordas arredondadas (transparentes)."""
    if img.mode != "RGBA":
        return img.convert("RGB")
    bg = Image.new("RGB", img.size, "white")
    bg.paste(img, (0, 0), img)
    return bg


def _resize_to_cracha_padrao(img: Image.Image) -> Image.Image:
    """Redimensiona a imagem do crachá para o tamanho padrão (CR80: 85.6mm x 53.98mm), mantendo proporção."""
    if img.size == (CRACHA_W, CRACHA_H):
        return img
    # Evita achatar: redimensionar mantendo proporção e depois encaixar no retângulo padrão
    ratio_w = CRACHA_W / img.width
    ratio_h = CRACHA_H / img.height
    ratio = min(ratio_w, ratio_h)
    new_w = max(1, int(img.width * ratio))
    new_h = max(1, int(img.height * ratio))
    resized = img.resize((new_w, new_h), Image.LANCZOS)
    if (new_w, new_h) == (CRACHA_W, CRACHA_H):
        return resized
    # Centralizar em canvas do tamanho exato (bordas brancas se a proporção for diferente)
    out = Image.new("RGBA", (CRACHA_W, CRACHA_H), (255, 255, 255, 0))
    x = (CRACHA_W - new_w) // 2
    y = (CRACHA_H - new_h) // 2
    out.paste(resized, (x, y), resized)
    return out


def gerar_pdf_cracha(cliente, evento) -> BytesIO:
    """
    Gera um PDF A4 com frente e verso do crachá lado a lado.
    Tamanho do crachá sempre o mesmo (padrão CRACHA_W x CRACHA_H), centralizado na folha.
    """
    frente = gerar_frente_cracha(cliente, evento)
    verso = gerar_verso_cracha(cliente)
    frente = _rgba_to_rgb_white(frente)
    verso = _rgba_to_rgb_white(verso)

    # Crachás já estão em tamanho padrão; espaço entre o par
    espaco_entre = 40
    bloco_w = CRACHA_W * 2 + espaco_entre
    bloco_h = CRACHA_H
    x0 = (A4_W - bloco_w) // 2
    y0 = (A4_H - bloco_h) // 2

    canvas = Image.new("RGB", (A4_W, A4_H), "white")
    canvas.paste(frente, (x0, y0))
    canvas.paste(verso, (x0 + CRACHA_W + espaco_entre, y0))

    pdf_buffer = BytesIO()
    canvas.save(pdf_buffer, format="PDF", resolution=300.0)
    pdf_buffer.seek(0)
    return pdf_buffer


def _fit_into_box(img: Image.Image, max_w: int, max_h: int) -> Image.Image:
    """Redimensiona mantendo proporção para caber em uma caixa."""
    if img.width <= 0 or img.height <= 0:
        return img
    ratio = min(max_w / img.width, max_h / img.height)
    new_w = max(1, int(img.width * ratio))
    new_h = max(1, int(img.height * ratio))
    return img.resize((new_w, new_h), Image.LANCZOS)


def gerar_pdf_crachas_lote(
    clientes: list,
    evento,
    *,
    por_pagina: int = 4,
    mirror_back: bool = False,
    incluir_guias: bool = False,
) -> BytesIO:
    """
    Gera um PDF em lote para A4: 4 crachás por folha (padrão A4).
    Frente e verso de cada crachá ficam LADO A LADO. Tamanho do crachá é sempre o mesmo.
    Grade 2 linhas x 4 colunas (2 pares por linha: frente, verso, frente, verso) para preencher a folha.
    """
    page_w, page_h = A4_W, A4_H
    margem = 72  # ~6 mm
    gap_x = 20
    gap_y = 24

    n_cols = 4
    n_rows = 2
    area_w = page_w - margem * 2
    area_h = page_h - margem * 2
    slot_w = (area_w - gap_x * (n_cols - 1)) // n_cols
    slot_h = (area_h - gap_y * (n_rows - 1)) // n_rows

    pages: list[Image.Image] = []

    def _new_page() -> Image.Image:
        return Image.new("RGB", (page_w, page_h), "white")

    def _slot_at(col: int, row: int) -> tuple[int, int, int, int]:
        x0 = margem + col * (slot_w + gap_x)
        y0 = margem + row * (slot_h + gap_y)
        return x0, y0, slot_w, slot_h

    for idx in range(0, len(clientes), por_pagina):
        chunk = clientes[idx : idx + por_pagina]

        page = _new_page()
        draw = ImageDraw.Draw(page)

        for i, cliente in enumerate(chunk):
            row = i // 2
            col_frente = (i % 2) * 2
            col_verso = (i % 2) * 2 + 1
            x0_f, y0_f, sw, sh = _slot_at(col_frente, row)
            x0_b, y0_b, _, _ = _slot_at(col_verso, row)

            frente = gerar_frente_cracha(cliente, evento)
            verso_img = gerar_verso_cracha(cliente)
            frente = _rgba_to_rgb_white(frente)
            verso_img = _rgba_to_rgb_white(verso_img)
            if mirror_back:
                verso_img = ImageOps.mirror(verso_img)

            frente_fit = _fit_into_box(frente, sw, sh)
            verso_fit = _fit_into_box(verso_img, sw, sh)

            fx = x0_f + (sw - frente_fit.width) // 2
            fy = y0_f + (sh - frente_fit.height) // 2
            bx = x0_b + (sw - verso_fit.width) // 2
            by = y0_b + (sh - verso_fit.height) // 2

            page.paste(frente_fit, (fx, fy))
            page.paste(verso_fit, (bx, by))

            if incluir_guias:
                draw.rectangle(
                    [fx - 4, fy - 4, fx + frente_fit.width + 4, fy + frente_fit.height + 4],
                    outline=(0, 0, 0),
                    width=1,
                )
                draw.rectangle(
                    [bx - 4, by - 4, bx + verso_fit.width + 4, by + verso_fit.height + 4],
                    outline=(0, 0, 0),
                    width=1,
                )

        pages.append(page)

    pdf_buffer = BytesIO()
    if not pages:
        empty = Image.new("RGB", (page_w, page_h), "white")
        pages = [empty]

    pages[0].save(
        pdf_buffer,
        format="PDF",
        save_all=True,
        append_images=pages[1:],
        resolution=300.0,
    )
    pdf_buffer.seek(0)
    return pdf_buffer

