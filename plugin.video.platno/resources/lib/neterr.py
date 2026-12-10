# -*- coding: utf-8 -*-
"""Krátky dôvod sieťovej chyby pre hlášku.

Text výnimky z requests obsahuje celú adresu, a v nej TMDB kľúč alebo osobný odkaz CZtor.
Do hlášky ani do kodi.log preto ide len druh chyby.
"""
import requests


def reason(exc):
    if isinstance(exc, requests.Timeout):
        return "vypršal čas spojenia"
    if isinstance(exc, requests.ConnectionError):
        return "chyba siete"
    return "chyba spojenia"
