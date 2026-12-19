"""Společné české texty příkazové řádky včetně podřízených příkazů."""
import argparse


def cesky(text):
    for puvodni, preklad in (
        ("usage: ", "Použití  "),
        ("positional arguments:", "Vstupní údaje"),
        ("optional arguments:", "Volby"),
        ("options:", "Volby"),
        ("show this help message and exit", "Zobrazit nápovědu"),
        ("the following arguments are required:", "Chybí povinné údaje"),
        ("unrecognized arguments:", "Neznámé volby"),
        ("invalid choice:", "Neplatná volba"),
        ("choose from", "vyber z možností"),
        ("expected one argument", "očekává se jeden údaj"),
        ("invalid int value:", "očekává se celé číslo"),
        ("invalid float value:", "očekává se číslo"),
        ("argument ", "volba "),
    ):
        text = text.replace(puvodni, preklad)
    return text


class Prikaz(argparse.ArgumentParser):
    def format_help(self):
        return cesky(super().format_help())

    def format_usage(self):
        return cesky(super().format_usage())

    def error(self, message):
        self.exit(2, f"{self.format_usage()}Chyba – {cesky(message)}\n")
