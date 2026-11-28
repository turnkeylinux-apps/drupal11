#!/usr/bin/python3
"""Set Drupal admin password, email and domain to serve

Option:
    --pass=     unless provided, will ask interactively
    --email=    unless provided, will ask interactively
    --domain=   hostname or IP address used to open Drupal
"""

import sys
import getopt
import json
from libinithooks import inithooks_cache
import shutil
import os
import ipaddress
import re
from urllib.parse import urlsplit
from pwd import getpwnam
from grp import getgrnam

from libinithooks.dialog_wrapper import Dialog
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

def set_owner(password=None, email=None, initial=False):
    """Update the original site owner by stable ID, including after renaming."""
    code = r'''
$values = json_decode(stream_get_contents(STDIN), TRUE, 512, JSON_THROW_ON_ERROR);
$user = \Drupal\user\Entity\User::load(1);
if (!$user) { throw new \RuntimeException('Drupal site owner (user ID 1) not found'); }
if ($values['password'] !== NULL) { $user->setPassword($values['password']); }
if ($values['email'] !== NULL) {
  $user->setEmail($values['email']);
  if ($values['initial']) { $user->set('init', $values['email']); }
}
$user->save();
if ($values['initial']) {
  $config = \Drupal::configFactory();
  $config->getEditable('contact.form.feedback')->set('recipients', [$values['email']])->save();
  $config->getEditable('update.settings')->set('notification.emails', [$values['email']])->save();
  $config->getEditable('system.site')->set('mail', $values['email'])->save();
}
'''
    subprocess.run(['turnkey-drush', 'php:eval', code],
                   input=json.dumps({'password': password, 'email': email, 'initial': initial}),
                   text=True, check=True)


def owner_email():
    code = (r'$u = \Drupal\user\Entity\User::load(1); '
            r'if (!$u) { throw new \RuntimeException("Drupal site owner (user ID 1) not found"); } '
            r'echo $u->getEmail();')
    result = subprocess.run(['turnkey-drush', 'php:eval', code],
                            capture_output=True, text=True, check=True)
    return result.stdout.strip()


def set_address(domain):
    conf = '/var/www/drupal10/web/sites/default/settings.php'
    conf_tmp = f'{conf}.tmp'
    shutil.move(conf, conf_tmp)
    domain_pattern = re.escape(domain)
    with open(conf_tmp) as fob_tmp:
        with open(conf, 'w') as fob:
            for line in fob_tmp:
                if line.startswith("$settings['trusted_host_patterns']"):
                    if line.endswith(';\n'):
                        line = f"$settings['trusted_host_patterns'] = ['^{domain_pattern}$'];\n"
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
    inithooks_cache.write('APP_DOMAIN', domain)


def prompt_address(dialog):
    current, _ = site_host(inithooks_cache.read('APP_DOMAIN') or '')
    while True:
        value = dialog.get_input(
            "Drupal 11 address",
            "Enter the hostname or IP address people use to open Drupal. "
            "You can change it later in Advanced Menu > Reconfigure.",
            current or '')
        domain, error = site_host(value)
        if not error:
            return domain
        dialog.error(error)


def main():
    try:
        opts, args = getopt.gnu_getopt(sys.argv[1:], "h",
                                       ['help', 'pass=', 'email=', 'domain='])
    except getopt.GetoptError as e:
        usage(e)

    password = email = domain = ''
    for opt, val in opts:
        if opt in ('-h', '--help'):
            usage()
        elif opt == '--pass':
            password = val
        elif opt == '--email':
            email = val
        elif opt == '--domain':
            domain = val

    if os.environ.get('_TURNKEY_RECONFIGURE'):
        d = Dialog('TurnKey Linux - Reconfigure Drupal')
        status, choice = d.console.menu(
            'Choose the setting to change.', title='Drupal 11',
            choices=[('address', 'Site address'),
                     ('email', 'Site owner email'),
                     ('password', 'Site owner password')],
            cancel_label='Back')
        if status != 'ok':
            return
        if choice == 'address':
            set_address(prompt_address(d))
        elif choice == 'email':
            email = d.get_email('Drupal 11 Email',
                                'Enter the email for the original site owner account.',
                                owner_email())
            set_owner(email=email)
            inithooks_cache.write('APP_EMAIL', email)
        elif choice == 'password':
            password = d.get_password('Drupal 11 Password',
                                      'Enter a new password for the original site owner account.')
            set_owner(password=password)
        return

    d = None
    if not password:
        d = Dialog('TurnKey Linux - First boot configuration')
        password = d.get_password('Drupal 11 Password',
                                  'Enter a password for the site owner account.')
    if not email:
        d = d or Dialog('TurnKey Linux - First boot configuration')
        email = d.get_email('Drupal 11 Email',
                            'Enter the email for the site owner account.',
                            'admin@example.com')
    if domain.upper() == 'DEFAULT' and os.environ.get('_TURNKEY_INIT') and sys.stdin.isatty():
        domain = ''
    if not domain:
        d = d or Dialog('TurnKey Linux - First boot configuration')
        domain = prompt_address(d)
    else:
        domain, error = site_host(domain)
        if error:
            print('Invalid Drupal address: ' + error, file=sys.stderr)
            sys.exit(1)

    set_owner(password=password, email=email, initial=True)
    inithooks_cache.write('APP_EMAIL', email)
    set_address(domain)
    print('Data updated; clearing caches')
    subprocess.run(['/etc/cron.hourly/drupal10'], check=True)

if __name__ == "__main__":
    main()
