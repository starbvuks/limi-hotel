"""TLS builders shared by the local security profile's HTTP services."""
import os
from http.server import ThreadingHTTPServer
from pathlib import Path
import ssl
from urllib.request import HTTPSHandler, ProxyHandler, build_opener

TLS = Path(os.getenv("HOTEL_TLS_DIR", "/run/hotel-tls"))
SECURE = os.getenv("HOTEL_SECURE") == "1"


def client_opener(directory=TLS, *, certificate=True):
    context = ssl.create_default_context(cafile=str(directory / "ca.pem"))
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    if certificate:
        context.load_cert_chain(directory / "peer.pem", directory / "peer.key")
    return build_opener(ProxyHandler({}), HTTPSHandler(context=context))


class TLSServer(ThreadingHTTPServer):
    def process_request_thread(self, request, address):
        try:
            request.settimeout(5)
            peer = self.tls_context.wrap_socket(request, server_side=True)
        except OSError:
            request.close()
            return
        super().process_request_thread(peer, address)


def protect(server, *, certificate_required=True):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(TLS / "server.pem", TLS / "server.key")
    context.load_verify_locations(TLS / "ca.pem")
    context.verify_mode = ssl.CERT_REQUIRED if certificate_required else ssl.CERT_OPTIONAL
    server.tls_context = context
    return server


def principal(connection):
    cert = connection.getpeercert()
    if not cert:
        return None
    return next((value for group in cert["subject"] for key, value in group if key == "commonName"), None)
