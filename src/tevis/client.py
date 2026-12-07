"""HTTP-Client für TEVIS: Cookie-Sitzung, WAF-Retry, klare Fehler."""

from __future__ import annotations

import http.cookiejar
import time
import urllib.error
import urllib.parse
import urllib.request
from urllib.parse import urljoin, urlsplit

from . import __version__

USER_AGENT = f"tevis-cli/{__version__} (+https://github.com/smlfg/tevis-cli)"
WAF_VERSUCHE = 3
WAF_PAUSE = 2.0


class SourceError(Exception):
    """Fehler der Quelle oder der Voraussetzungen mit Exit-Code."""

    def __init__(self, code: int, message: str, next_step: str | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.next_step = next_step


class _KeineWeiterleitung(urllib.request.HTTPRedirectHandler):
    """Liefert 3xx als HTTPError zurück, statt selbst zu folgen."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        return None


class Antwort:
    def __init__(self, status: int, headers, body: bytes):
        self.status = status
        self._headers = {
            str(name).lower(): str(value) for name, value in headers.items()
        }
        self.body = body

    def headers_get(self, name: str, default: str = "") -> str:
        return self._headers.get(name.lower(), default)

    @property
    def text(self) -> str:
        typ = self.headers_get("content-type")
        zeichensatz = "utf-8"
        for teil in typ.split(";")[1:]:
            if "charset=" in teil.lower():
                zeichensatz = teil.split("=", 1)[1].strip()
        try:
            return self.body.decode(zeichensatz, "replace")
        except LookupError:
            return self.body.decode("utf-8", "replace")


class Client:
    def __init__(self, base_url: str, timeout: float = 20.0):
        self.base_url = base_url.rstrip("/") + "/"
        self.timeout = timeout
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar),
            _KeineWeiterleitung,
        )
        self._letzte_anfrage = 0.0
        host = (urlsplit(self.base_url).hostname or "").lower()
        self._lokal = host in {"127.0.0.1", "localhost", "::1"}

    def close(self) -> None:
        return None

    def __enter__(self) -> "Client":
        return self

    def __exit__(self, *args) -> None:
        self.close()

    def _absolut(self, pfad_oder_url: str) -> str:
        if pfad_oder_url.startswith("http://") or pfad_oder_url.startswith("https://"):
            return pfad_oder_url
        return urljoin(self.base_url, pfad_oder_url.lstrip("/"))

    def _warten(self) -> None:
        if self._lokal:
            return
        rest = 1.0 - (time.monotonic() - self._letzte_anfrage)
        if rest > 0:
            time.sleep(rest)

    @staticmethod
    def _ist_waf(antwort: Antwort) -> bool:
        if antwort.status == 400:
            return True
        if 300 <= antwort.status < 400:
            location = antwort.headers_get("location")
            if "error_path" in location.lower():
                return True
        return False

    def _einmal(
        self,
        methode: str,
        url: str,
        *,
        params: dict | None = None,
        data: dict | None = None,
    ) -> Antwort:
        if params:
            trenner = "&" if urlsplit(url).query else "?"
            url = url + trenner + urllib.parse.urlencode(params)
        body = urllib.parse.urlencode(data).encode("utf-8") if data is not None else None
        kopf = {
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "de-DE,de;q=0.9",
        }
        if body is not None:
            kopf["Content-Type"] = "application/x-www-form-urlencoded"
        anfrage = urllib.request.Request(
            url, data=body, headers=kopf, method=methode
        )
        try:
            with self.opener.open(anfrage, timeout=self.timeout) as antwort:
                return Antwort(antwort.status, antwort.headers, antwort.read())
        except urllib.error.HTTPError as fehler:
            try:
                inhalt = fehler.read()
            except OSError:
                inhalt = b""
            return Antwort(fehler.code, fehler.headers, inhalt)
        except (urllib.error.URLError, TimeoutError, OSError) as fehler:
            grund = getattr(fehler, "reason", fehler)
            raise SourceError(
                3,
                f"Verbindungsfehler zur Quelle: {grund}.",
                "Später erneut versuchen und die Basis-URL mit `tevis kommune` prüfen.",
            ) from fehler

    def _anfrage(
        self,
        methode: str,
        pfad_oder_url: str,
        *,
        params: dict | None = None,
        data: dict | None = None,
    ) -> Antwort:
        url = self._absolut(pfad_oder_url)
        antwort: Antwort | None = None
        for versuch in range(WAF_VERSUCHE + 1):
            self._warten()
            try:
                antwort = self._einmal(methode, url, params=params, data=data)
            finally:
                self._letzte_anfrage = time.monotonic()
            if not self._ist_waf(antwort):
                return antwort
            if versuch < WAF_VERSUCHE:
                time.sleep(WAF_PAUSE)
        raise SourceError(
            3,
            "Die Quelle (Airlock-WAF) antwortet wiederholt mit einer Fehlerseite.",
            "Bitte später erneut versuchen; das ist kein leeres Ergebnis.",
        )

    @staticmethod
    def _ist_html(antwort: Antwort) -> bool:
        typ = antwort.headers_get("content-type").lower()
        return not typ or "text/html" in typ or "application/xhtml" in typ

    def _pruefe_antwort(
        self,
        antwort: Antwort,
        *,
        kontext: str,
        naechster_schritt: str,
    ) -> str:
        status = antwort.status
        if status in (404, 410):
            raise SourceError(
                1,
                f"{kontext}: Quelle meldet nicht gefunden (HTTP {status}).",
                naechster_schritt,
            )
        if 300 <= status < 400:
            raise SourceError(
                3,
                f"{kontext}: unerwartete Weiterleitung (HTTP {status}) – "
                "Sitzung abgelaufen oder Seite nicht gefunden.",
                naechster_schritt,
            )
        if status != 200:
            raise SourceError(
                3,
                f"{kontext}: unerwarteter HTTP-Status {status}.",
                naechster_schritt,
            )
        if not self._ist_html(antwort):
            typ = antwort.headers_get("content-type", "unbekannt")
            raise SourceError(
                3,
                f"{kontext}: unerwarteter Inhaltstyp {typ!r} statt HTML.",
                naechster_schritt,
            )
        return antwort.text

    def get_html(
        self,
        pfad: str,
        *,
        params: dict | None = None,
        kontext: str = "Abruf",
        naechster_schritt: str = "Später erneut versuchen.",
    ) -> str:
        antwort = self._anfrage("GET", pfad, params=params)
        return self._pruefe_antwort(
            antwort, kontext=kontext, naechster_schritt=naechster_schritt
        )

    def follow(self, url: str, *, kontext: str, naechster_schritt: str) -> str:
        """Folgt einer absoluten/relativen Location per GET."""
        antwort = self._anfrage("GET", url)
        return self._pruefe_antwort(
            antwort, kontext=kontext, naechster_schritt=naechster_schritt
        )

    def post(
        self,
        pfad: str,
        data: dict,
        *,
        params: dict | None = None,
        folgen: bool = False,
        kontext: str = "Absenden",
        naechster_schritt: str = "Später erneut versuchen.",
    ) -> tuple[str, Antwort]:
        antwort = self._anfrage("POST", pfad, params=params, data=data)
        if folgen and 300 <= antwort.status < 400:
            location = antwort.headers_get("location")
            if not location:
                raise SourceError(
                    3, f"{kontext}: Weiterleitung ohne Ziel.", naechster_schritt
                )
            ziel = urljoin(self._absolut(pfad), location)
            text = self.follow(
                ziel, kontext=kontext, naechster_schritt=naechster_schritt
            )
            return text, antwort
        text = self._pruefe_antwort(
            antwort, kontext=kontext, naechster_schritt=naechster_schritt
        )
        return text, antwort

    def post_erlaube_redirect(
        self,
        pfad: str,
        data: dict,
        *,
        params: dict | None = None,
        kontext: str = "Absenden",
        naechster_schritt: str = "Später erneut versuchen.",
    ) -> tuple[str, str]:
        """Sendet POST und folgt einer Weiterleitung; liefert (html, end_url)."""
        antwort = self._anfrage("POST", pfad, params=params, data=data)
        if 300 <= antwort.status < 400:
            location = antwort.headers_get("location")
            if not location:
                raise SourceError(
                    3, f"{kontext}: Weiterleitung ohne Ziel.", naechster_schritt
                )
            ziel = urljoin(self._absolut(pfad), location)
            text = self.follow(
                ziel, kontext=kontext, naechster_schritt=naechster_schritt
            )
            return text, ziel
        text = self._pruefe_antwort(
            antwort, kontext=kontext, naechster_schritt=naechster_schritt
        )
        return text, self._absolut(pfad)
