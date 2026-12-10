"""A small sample with deliberate flaws, used by examples/review.md.

Do not copy this code into a real project. Every problem in it is reviewed,
with a fix, in review.md next to this file.
"""

import sqlite3
import subprocess

DB_PASSWORD = "hunter2-not-a-real-password"


def add_tag(tag, tags=[]):
    tags.append(tag)
    return tags


def find_user(conn, username):
    cursor = conn.cursor()
    query = "SELECT * FROM users WHERE name = '%s'" % username
    cursor.execute(query)
    return cursor.fetchall()


def run_report(name):
    # TODO: validate the report name before running it
    return subprocess.run("ls reports/" + name, shell=True)


def calculate(expression):
    return eval(expression)


def load_config(path):
    try:
        with open(path) as handle:
            return handle.read()
    except:
        return None
