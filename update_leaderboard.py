import os
import re
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlparse

import requests

CANAIS = {"kick": "al1ss0nl", "youtube": "al1ss0n"}
BOTRIX_API_URL = "https://botrix.live/api/public/leaderboard"
KICK_STATUS_URL = f"https://kick.com/api/v2/channels/{CANAIS['kick']}"
YOUTUBE_LIVE_URL = f"https://www.youtube.com/@{CANAIS['youtube']}/live"
PLATAFORMAS = ("kick", "youtube")

JSONBIN_BIN_ID = "6ad0da85ac6210605a33fee6"
JSONBIN_URL = f"https://api.jsonbin.io/v3/b/{JSONBIN_BIN_ID}"
JSONBIN_LATEST_URL = f"{JSONBIN_URL}/latest"


def agora_utc():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def get_json(url, params=None):
    response = requests.get(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; AL1SS0NL-Leaderboard/1.0)",
            "Accept": "application/json",
        },
        params=params,
        timeout=30,
    )
    if not response.ok:
        print(f"Erro HTTP {response.status_code} ao consultar: {response.url}")
        print(f"Resposta do servidor: {response.text[:1000]}")
    response.raise_for_status()
    return response.json()


def extrair_lista(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("record", "data", "users", "results"):
            value = data.get(key)
            if isinstance(value, list):
                return value
    raise ValueError("Formato inesperado da API BotRix: " + str(data)[:1000])


def normalizar_usuario(item, plataforma):
    if not isinstance(item, dict):
        return None
    nome = (
        item.get("name") or item.get("username") or item.get("displayName")
        or item.get("display_name") or item.get("user")
    )
    pontos = item.get("points")
    if pontos is None:
        pontos = item.get("current")
    if pontos is None:
        pontos = item.get("score")
    if not nome or pontos is None:
        return None
    try:
        pontos = int(float(pontos))
    except (TypeError, ValueError, OverflowError):
        return None
    return {
        "name": str(nome),
        "points": pontos,
        "platform": plataforma,
        "avatar": item.get("avatar") or item.get("profileImage") or "",
    }


def buscar_plataforma(plataforma):
    data = get_json(
        BOTRIX_API_URL,
        params={"user": CANAIS[plataforma], "platform": plataforma, "mode": "points"},
    )
    ranking = [
        usuario for item in extrair_lista(data)
        if (usuario := normalizar_usuario(item, plataforma)) is not None
    ]
    print(f"BotRix/{plataforma}: {len(ranking)} usuários encontrados")
    if not ranking and plataforma == "kick":
        raise RuntimeError("Ranking da Kick vazio; dados existentes serão preservados.")
    return ranking


def buscar_status_kick():
    data = get_json(KICK_STATUS_URL)
    if not isinstance(data, dict) or "livestream" not in data:
        raise ValueError("Resposta da Kick sem o campo livestream.")
    return data["livestream"] is not None


def buscar_status_youtube():
    response = requests.get(
        YOUTUBE_LIVE_URL,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
            "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
        },
        allow_redirects=True,
        timeout=30,
    )
    response.raise_for_status()
    page = response.text
    parsed = urlparse(response.url)
    query = parse_qs(parsed.query)
    redirected_to_video = (
        parsed.path == "/watch" and bool(query.get("v"))
    ) or bool(re.match(r"^/live/[^/]+", parsed.path))
    return (
        redirected_to_video
        or "BADGE_STYLE_TYPE_LIVE_NOW" in page
        or '"isLiveNow":true' in page
        or '"isLiveNow": true' in page
    )


def ler_jsonbin_atual():
    try:
        data = get_json(JSONBIN_LATEST_URL)
        record = data.get("record", data) if isinstance(data, dict) else data
        if isinstance(record, list):
            return {"ranking": record, "streams": {}}
        if isinstance(record, dict):
            return {"ranking": record.get("ranking", []), "streams": record.get("streams", {})}
    except Exception as erro:
        print(f"Leitura do JSONbin falhou: {erro}")
    return {"ranking": [], "streams": {}}


def publicar_jsonbin(conteudo):
    secret = os.environ.get("JSONBIN_SECRET_KEY")
    if not secret:
        raise RuntimeError("Secret JSONBIN_SECRET_KEY não configurado no GitHub.")
    response = requests.put(
        JSONBIN_URL,
        headers={"Content-Type": "application/json", "X-Master-Key": secret},
        json=conteudo,
        timeout=30,
    )
    if not response.ok:
        print(f"Erro ao atualizar JSONbin: HTTP {response.status_code}")
        print(response.text[:1000])
    response.raise_for_status()
    print("JSONbin atualizado com ranking e status das lives.")


def main():
    anterior = ler_jsonbin_atual()
    ranking_final = anterior.get("ranking", [])
    status_anterior = anterior.get("streams", {})

    try:
        todos = []
        for plataforma in PLATAFORMAS:
            todos.extend(buscar_plataforma(plataforma))
        unicos = {}
        for usuario in todos:
            chave = (usuario["name"].strip().casefold(), usuario["platform"])
            atual = unicos.get(chave)
            if atual is None or usuario["points"] > atual["points"]:
                unicos[chave] = usuario
        ordenados = sorted(unicos.values(), key=lambda user: user["points"], reverse=True)
        ranking_novo = [
            {"rank": pos, "name": user["name"], "points": user["points"],
             "platform": user["platform"], "avatar": user.get("avatar", "")}
            for pos, user in enumerate(ordenados[:5], start=1)
        ]
        if ranking_novo:
            ranking_final = ranking_novo
    except Exception as erro:
        print(f"Ranking não atualizado; mantendo último salvo: {erro}")

    status_atual = {}
    consultas = {"kick": buscar_status_kick, "youtube": buscar_status_youtube}
    for plataforma, consulta in consultas.items():
        try:
            online = consulta()
            status_atual[plataforma] = {"online": online, "checked_at": agora_utc()}
            print(f"Status {plataforma}: {'AO VIVO' if online else 'offline'}")
        except Exception as erro:
            print(f"Consulta de status {plataforma} falhou: {erro}")
            status_atual[plataforma] = status_anterior.get(
                plataforma, {"online": None, "checked_at": None}
            )

    publicar_jsonbin({
        "ranking": ranking_final,
        "streams": status_atual,
        "updated_at": agora_utc(),
    })


if __name__ == "__main__":
    main()
