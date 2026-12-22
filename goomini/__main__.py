"""CLI entrypoint for Goomini."""

from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Sequence

from . import __version__
from .agy_cli import fetch_usage
from .config import load_settings
from .dbus_service import get_running_version, is_instance_running, send_dbus_command
from .self_update import is_newer_version


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="goomini", description="Intégration desktop KDE Plasma 6 pour Gemini via agy-cli")
    parser.add_argument("--show", action="store_true", help="Ouvrir / afficher la fenêtre principale")
    parser.add_argument("--minimized", action="store_true", help="Démarrer dans la barre système uniquement")
    parser.add_argument("--hud", action="store_true", help="Ouvrir directement la barre rapide (HUD)")
    parser.add_argument("--toggle-hud", action="store_true", help="Afficher / masquer la barre rapide (HUD)")
    parser.add_argument("--hud-new", action="store_true", help="Ouvrir la barre rapide sur une nouvelle conversation")
    parser.add_argument("--toggle-hud-new", action="store_true", help="Afficher/masquer le HUD sur une nouvelle conversation")
    parser.add_argument("--ask", metavar="PROMPT", default="", help="Envoyer une question à Gemini")
    parser.add_argument("--ask-hud", metavar="PROMPT", default="", help="Poser une question via le HUD")
    parser.add_argument("--project-dir", metavar="DIR", default="", help="Ouvrir un dossier comme projet")
    parser.add_argument("--attach", nargs="+", metavar="FILE", help="Joindre des fichiers à la conversation")
    parser.add_argument("--ask-files", nargs="+", metavar="FILE", help="Analyser et résumer les fichiers indiqués")
    parser.add_argument("--capture", action="store_true", help="Capturer une région de l'écran et envoyer au HUD")
    parser.add_argument("--dictate", action="store_true", help="Démarrer/arrêter la dictée vocale globale (Quick Write)")
    parser.add_argument("--dictate-edit", action="store_true", help="Modifier le texte sélectionné par la voix")
    parser.add_argument("--open-conv", metavar="ID", default="", help="Reprendre une conversation par ID")
    parser.add_argument("--usage", action="store_true", help="Afficher le quota agy en JSON et quitter")
    parser.add_argument("--install-integrations", action="store_true", help="Installer les intégrations KDE (menu, KRunner, Dolphin, Plasmoid, raccourcis)")
    parser.add_argument("--replace", action="store_true", help="Fermer l'instance en cours et prendre le relais")
    parser.add_argument("--quit", action="store_true", help="Quitter l'instance en cours")
    return parser


def _wait_for_exit(timeout: float = 4.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not is_instance_running():
            return True
        time.sleep(0.1)
    return not is_instance_running()


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.install_integrations:
        from .installer import install_integrations

        ok, msg = install_integrations()
        print(msg, file=sys.stdout if ok else sys.stderr)
        return 0 if ok else 1

    if args.usage:
        settings = load_settings()
        report = fetch_usage(settings.agy_binary)
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
        return 0 if not report.error else 1

    # Forward to existing instance over D-Bus if running
    if args.quit:
        return 0 if send_dbus_command("Quit") else 1

    if is_instance_running():
        running_ver = get_running_version()
        if args.replace or (running_ver and is_newer_version(__version__, running_ver)):
            send_dbus_command("Quit")
            _wait_for_exit(timeout=4.0)
        else:
            if args.toggle_hud_new and send_dbus_command("ToggleHudNew"):
                return 0
            if args.hud_new and send_dbus_command("ShowHudNew"):
                return 0
            if args.toggle_hud and send_dbus_command("ToggleHud"):
                return 0
            if args.hud and send_dbus_command("ShowHud"):
                return 0
            if args.ask_hud and send_dbus_command("AskHud", args.ask_hud):
                return 0
            if args.ask and send_dbus_command("Ask", args.ask):
                return 0
            if args.project_dir and send_dbus_command("OpenProject", args.project_dir):
                return 0
            if args.attach and send_dbus_command("AttachFiles", args.attach):
                return 0
            if args.ask_files and send_dbus_command("AskAboutFiles", args.ask_files):
                return 0
            if args.capture and send_dbus_command("CaptureAndAsk"):
                return 0
            if args.dictate_edit and send_dbus_command("ToggleDictationEdit"):
                return 0
            if args.dictate and send_dbus_command("ToggleDictation"):
                return 0
            if args.open_conv and send_dbus_command("OpenConversation", args.open_conv):
                return 0
            if args.show and send_dbus_command("Show"):
                return 0
            # Default invocation with no args: bring running window to front
            if len(sys.argv) == 1 and send_dbus_command("Show"):
                return 0

    from .app import GoominiApp

    app = GoominiApp(
        start_minimized=args.minimized,
        initial_hud=bool(args.hud or args.toggle_hud or args.hud_new or args.toggle_hud_new or args.ask_hud),
        initial_ask=args.ask_hud or args.ask,
        initial_project=args.project_dir,
        initial_attach=args.attach,
        initial_ask_files=args.ask_files,
        initial_dictate="edit" if args.dictate_edit else ("dictate" if args.dictate else ""),
    )
    if args.capture:
        from PySide6.QtCore import QTimer

        QTimer.singleShot(500, lambda: app._controller.captureScreenshot("region", "hud"))
    return app.run()


if __name__ == "__main__":
    raise SystemExit(main())
