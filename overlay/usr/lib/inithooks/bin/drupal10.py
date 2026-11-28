#!/usr/bin/python3
"""Set Drupal admin password, email and domain to serve

Option:
    --pass=     unless provided, will ask interactively
    --email=    unless provided, will ask interactively
    --domain=   hostname or IP address used to open Drupal
"""

import sys
import getopt
from libinithooks import inithooks_cache
import time
import shutil
import os
import ipaddress
import re
from urllib.parse import urlsplit
from pwd import getpwnam
from grp import getgrnam

from libinithooks.dialog_wrapper import Dialog
from mysqlconf import MySQL

import subprocess

def usage(s=None):
    if s:
        print("Error:", s, file=sys.stderr)
    print("Syntax: %s [options]" % sys.argv[0], file=sys.stderr)
    print(__doc__, file=sys.stderr)
    sys.exit(1)

def site_host(value):
    """Return a validated host for Drupal's trusted-host pattern."""
    error = "Enter the hostname or IP address people use to open Drupal."
    try:
        address = urlsplit('//' + value.strip())
        host, port = address.hostname, address.port
    except ValueError:
        return None, error
    if (not host or port == 0 or address.username or address.password or
            address.path or address.query or address.fragment):
        return None, error
    host = host.lower().rstrip('.')
    if host in ('default', 'example.com', 'www.example.com'):
        return None, error
    try:
        host = str(ipaddress.ip_address(host))
    except ValueError:
        if (len(host) > 253 or not all(re.fullmatch(
                r'(?!-)[a-z0-9-]{1,63}(?<!-)', label) for label in host.split('.'))):
            return None, error
    return host, None

def main():
    try:
        opts, args = getopt.gnu_getopt(sys.argv[1:], "h",
                                       ['help', 'pass=', 'email=', 'domain='])
    except getopt.GetoptError as e:
        usage(e)

    password = ""
    email = ""
    domain = ""
    for opt, val in opts:
        if opt in ('-h', '--help'):
            usage()
        elif opt == '--pass':
            password = val
        elif opt == '--email':
            email = val
        elif opt == '--domain':
            domain = val

    if not password:
        d = Dialog('TurnKey Linux - First boot configuration')
        password = d.get_password(
            "Drupal 11 Password",
            "Enter new password for the Drupal 'admin' account.")

    if not email:
        if 'd' not in locals():
            d = Dialog('TurnKey Linux - First boot configuration')

        email = d.get_email(
            "Drupal 11 Email",
            "Enter email address for the Drupal 'admin' account.",

            "admin@example.com")

    inithooks_cache.write('APP_EMAIL', email)

    if domain.upper() == 'DEFAULT' and os.environ.get('_TURNKEY_INIT') and sys.stdin.isatty():
        domain = ''

    if not domain:
        if 'd' not in locals():
            d = Dialog('TurnKey Linux - First boot configuration')
        current, _ = site_host(inithooks_cache.read('APP_DOMAIN') or '')
        while True:
            value = d.get_input(
                "Drupal 11 address",
                "Enter the hostname or IP address people use to open Drupal. "
                "You can change it later in Advanced Menu > Reconfigure.",
                current or '')
            domain, error = site_host(value)
            if not error:
                break
            d.error(error)
    else:
        domain, error = site_host(domain)
        if error:
            print('Invalid Drupal address: ' + error, file=sys.stderr)
            sys.exit(1)

    inithooks_cache.write('APP_DOMAIN', domain)

    m = MySQL()
    m.execute('UPDATE drupal10.users_field_data SET mail=%s WHERE name=\"admin\";', (email,))
    m.execute('UPDATE drupal10.users_field_data SET init=%s WHERE name=\"admin\";', (email,))
    subprocess.run([
        'turnkey-drush', '-y', 'config-set', 'contact.form.feedback',
        'recipients', email
    ], check=True)
    subprocess.run([
        'turnkey-drush', '-y', 'config-set', 'update.settings',
        'notification.emails.0', email
    ], check=True)
    subprocess.run([
        'turnkey-drush', '-y', 'config-set', 'system.site', 'mail', email
    ], check=True)
    subprocess.run(['turnkey-drush', 'user-password', 'admin', password], check=True)
    conf = '/var/www/drupal10/web/sites/default/settings.php'
    conf_tmp = f'{conf}.tmp'
    shutil.move(conf, conf_tmp)
    domain = re.escape(domain)
    with open(conf_tmp) as fob_tmp:
        with open(conf, 'w') as fob:
            for line in fob_tmp:
                if line.startswith("$settings['trusted_host_patterns']"):
                    if line.endswith(';\n'):
                        line = f"$settings['trusted_host_patterns'] = ['^{domain}$'];\n"
                    else:
                        print(f"Expected trusted_host_patterns line not found in {conf}",
                              file=sys.stderr)
                        shutil.move(conf_tmp, conf)
                        sys.exit(1)
                fob.write(line)
    os.remove(conf_tmp)
    # restore conf file default perms; i.e. owned by www-data:www-data and read-only
    uid = getpwnam('www-data').pw_uid
    gid = getgrnam('www-data').gr_gid
    os.chown(conf, uid, gid)
    os.chmod(conf, 0o444)
    # PHP's Apache opcache can retain the previous trusted-host pattern after
    # settings.php is replaced. Restart only when Apache is already running.
    if subprocess.run(['systemctl', 'is-active', '--quiet', 'apache2']).returncode == 0:
        subprocess.run(['systemctl', 'restart', 'apache2'], check=True)
    print('Data updated; clearing caches')
    subprocess.run(['/etc/cron.hourly/drupal10'], check=True)

if __name__ == "__main__":
    main()
