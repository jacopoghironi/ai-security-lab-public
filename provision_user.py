"""Trusted console setup/reset, never an HTTP endpoint or password argument."""

import argparse
from getpass import getpass
from pathlib import Path

from authentication import AuthenticatedDocumentService
from database import SQLiteDocumentStore
from sample_data import USERS


def main():
    parser = argparse.ArgumentParser(description='Set a lab-only password locally; revokes existing sessions.')
    parser.add_argument('user_id', choices=tuple(USERS))
    user_id = parser.parse_args().user_id
    path = Path(__file__).parent / 'data/lab.sqlite3'
    if not path.is_file():
        raise SystemExit('Existing lab database required.')
    password = getpass('New lab-only passphrase (15-128 characters): ')
    confirmation = getpass('Repeat passphrase: ')
    if password != confirmation:
        raise SystemExit('Passphrases differ. Nothing saved.')
    try:
        with SQLiteDocumentStore(path) as store:
            AuthenticatedDocumentService(store).set_password(user_id, password)
    except ValueError:
        raise SystemExit('Invalid user or passphrase. Nothing saved.') from None
    print('Lab password set. Previous sessions for this user were revoked.')


if __name__ == '__main__':
    main()
