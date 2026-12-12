"""Local account overview and explicit, user-initiated ChatGPT selection."""
from __future__ import annotations

import argparse
import contextlib
import sys
import webbrowser

from aksorsia.workstation import profiles
from freehand import daemon
from freehand.runtime import auth


def _text(value: str) -> str:
    return ''.join(c for c in value if c.isprintable())[:160]


def _open(url: str) -> None:
    if not webbrowser.open(url):
        raise auth.AuthError('Browser unavailable')


def main(argv: list[str]) -> int:
    select = argv[0] == 'swap'
    parser = argparse.ArgumentParser(prog=f'aksorsia {argv[0]}', description=(
        'Выбрать сохранённый профиль через официальный вход ChatGPT.' if select
        else 'Показать локальные профили ChatGPT без обращения к сети.'))
    if select:
        parser.add_argument('number', nargs='?', type=int, help='Номер из aksorsia accounts')
    else:
        parser.add_argument('--show-email', action='store_true', help='Показать адреса в этом терминале')
    args = parser.parse_args(argv[1:])
    try:
        rows = profiles()['accounts']
    except (OSError, ValueError):
        print('Не удалось прочитать профили Aksorsia.', file=sys.stderr)
        return 1
    if not rows:
        print('Профилей пока нет. Для входа: aksorsia login')
        return 1 if select else 0
    if not select or args.number is None:
        first_email: dict[str, int] = {}
        for n, row in enumerate(rows, 1):
            status = ('нужен вход' if not row['connected'] else
                      'доступ к плану разрешён' if row['plan_usage'] else 'нет разрешения на план')
            address = ' · ' + _text(row['email']) if not select and args.show_email and row['email'] else ''
            email = (row.get('email') or '').strip().casefold()
            if email and (original := first_email.setdefault(email, n)) != n:
                address += f' · тот же email, что у №{original}'
            print(f"{n}. {_text(row['label'])}{address} — {status}" + ('  [активен]' if row['active'] else ''))
        if not select:
            print('Данные локальные, не остаток квоты. Выбор: aksorsia swap НОМЕР')
            return 0
        if not sys.stdin.isatty():
            parser.error('Укажите номер профиля.')
        try:
            answer = input('Номер профиля (Enter — отмена): ').strip()
        except (KeyboardInterrupt, EOFError):
            return 130
        if not answer:
            return 0
        if not answer.isdecimal() or len(answer) > 6:
            parser.error('Введите номер из списка.')
        args.number = int(answer)
    if not 1 <= args.number <= len(rows):
        parser.error(f'Выберите номер от 1 до {len(rows)}.')
    target = rows[args.number - 1]
    if target['active'] and target['connected'] and target['plan_usage']:
        print(f'Профиль №{args.number} уже активен.')
        return 0
    if auth.auth_base() != 'https://auth.openai.com':
        print('Выбор профиля доступен только через официальный вход OpenAI.', file=sys.stderr)
        return 1
    state = daemon.read_state()
    if state and (daemon.ping(state) or {}).get('busy'):
        print('Дождитесь завершения активной задачи Aksorsia.', file=sys.stderr)
        return 1
    print(f'Профиль №{args.number}. Подтвердите вход в браузере. При продолжении старой беседы её контекст '
          'будет доступен выбранному аккаунту. Сейчас сообщение не отправляется.', flush=True)
    try:
        auth.login(auth.Store(), account_id=target['id'], open_browser=_open, notify=lambda _: None)
    except KeyboardInterrupt:
        print('Вход отменён.', file=sys.stderr)
        return 130
    except (auth.AuthError, OSError, ValueError, webbrowser.Error):
        print('Вход не подтверждён. Проверьте выбранный аккаунт и разрешение на использование плана. '
              'Текущий профиль: aksorsia accounts', file=sys.stderr)
        return 1
    with contextlib.suppress(OSError):
        (auth.home() / 'models.json').unlink(missing_ok=True)
    print(f'Выбран профиль №{args.number}.')
    return 0
