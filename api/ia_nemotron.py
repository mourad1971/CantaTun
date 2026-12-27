import os, json, urllib.request

_CACHE = {}

def synthese_bvmt(tk: str, nm: str, px: float, var_p: float, rsi: float, sma20: float, sma50: float, sig: str) -> tuple[str, str]:
    key_c = (tk, round(px, 3), sig)
    if key_c in _CACHE:
        return (_CACHE[key_c][0] + " | Options VIP (par jeton) : Rapport Ingenierie 12p, Manuel Execution TWAP/Blocs & Contre-Expertise PDF.", _CACHE[key_c][1])
    local = f"{nm} ({tk}) cote {px:.3f} DT ({var_p:+.2f} %). Signal {sig} : MM20 a {sma20:.3f} DT face a MM50 a {sma50:.3f} DT, avec un RSI(14) de {rsi:.1f}. Surveillance des seuils techniques BVMT recommandee."
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        return (local + " | Options VIP (par jeton) : Rapport Ingenierie 12p, Manuel Execution TWAP/Blocs & Contre-Expertise PDF."), "Quantitatif Local"
    try:
        prompt = f"Analyse BVMT concise (3 phrases max, francais pro, sans markdown) pour {nm} ({tk}): cours {px:.3f} DT ({var_p:+.2f}%), MM20={sma20:.3f}, MM50={sma50:.3f}, RSI14={rsi:.1f}, signal={sig}."
        body = json.dumps({"model": "nvidia/nemotron-3-ultra-550b-a55b:free", "messages": [{"role": "user", "content": prompt}], "max_tokens": 220, "temperature": 0.2}).encode("utf-8")
        req = urllib.request.Request("https://openrouter.ai", data=body, headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=7) as resp:
            txt = json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"].strip()
        if txt:
            _CACHE[key_c] = (txt, "Nemotron-3-Ultra")
            return (_CACHE[key_c][0] + " | Options VIP (par jeton) : Rapport Ingenierie 12p, Manuel Execution TWAP/Blocs & Contre-Expertise PDF.", _CACHE[key_c][1])
    except Exception:
        pass
    return (local + " | Options VIP (par jeton) : Rapport Ingenierie 12p, Manuel Execution TWAP/Blocs & Contre-Expertise PDF."), "Quantitatif Local"