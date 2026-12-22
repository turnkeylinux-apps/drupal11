Drupal 11 - Content Management Framework
========================================

`Drupal`_ is an open source content management platform licensed under
the GPL. Equipped with a powerful blend of features, Drupal can support
a variety of websites ranging from personal blogs, corporate brochures
and large community-driven websites.

This appliance includes all the standard features in `TurnKey Core`_,
and on top of that:

- Drupal 11 configurations:
   
   - Installed (using composer_) from upstream source code to /var/www/drupal10.
     As of v16.1, doc root is owned by www-data (webserver user). This new
     default eases management (especially with tools such as the turnkey script
     wrappers) but also has potential security implications.

     **Security note**: Updates to Drupal require supervision so
     they **ARE NOT** configured to install automatically. See below for
     updating Drupal. See the `Drupal update documentation`_ for details.

   - Includes drush_ and composer_ for command line administration,
     configuration and development. The ``turnkey-drush`` and turnkey-composer_
     wrappers run these tools as the www-data user.

   - Drupal security update alerts delivered to your inbox - requires
     `Security Alerts`_ ('secalerts') be enabled on firstboot with a valid
     email address.

   - **Note** - For trouble free commandline usage (i.e. Composer or Drush)
     PHP RAM limit may need to be bumped to 2048MB. For that to work, the
     system requires at least 2GB+ free memory (physical &/or virtual; i.e.
     swap - a temporary swap file is acceptable).

- Bundled Drupal 11 modules and dependencies (installed to
  /var/www/drupal10/web/modules/contrib):

   - `Field group`_: Allows fields to be grouped together.
   - `Google analytics`_: Adds Google Analytics js tracking code to all
     your site's pages.
   - `Imce`_: Powerful image file uploader and browser, with support for
     on the fly resizing.
   - `PathAuto`_: Auto-generate search engine friendly URLs (SEO).
   - `Token`_: Provides a shared API for replacement of textual
     placeholders with actual data.

   Note: Only some modules are enabled by default. To enable/disable 
     modules, navigate to **Administer > Modules** (or
     http://example.com/admin/modules). Some modules may require
     additional configuration and/or permissions settings.

- SSL support out of the box.
- `Adminer`_ administration frontend for MySQL (listening on port
  12322 - uses SSL).
- Postfix MTA (bound to localhost) to allow sending of email (e.g.,
  password recovery).
- Webmin modules for configuring Apache2, PHP, MySQL and Postfix.

Supervised Manual Drupal Update
-------------------------------

Security update for Drupal 11.4 sites
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

TurnKey Drupal 11 versions 19.1 and 19.1.1 shipped with Drupal 11.4.14.
Update immediately if your site still runs that version. Drupal 11.4.15
fixes a critical information disclosure issue in the core JSON:API module.
Debian automatic security updates cover system packages. Drupal core is
updated through Composer.

Back up the database, site files and Composer project before updating.
From a root shell on a standard TurnKey Drupal 11.4 installation, run::

    cd /var/www/drupal10
    turnkey-composer update \
      drupal/core-recommended:11.4.15 \
      drupal/core-composer-scaffold:11.4.15 \
      drupal/core-project-message:11.4.15 \
      drupal/core-recipe-unpack:11.4.15 \
      composer/installers 'symfony/cache:^7.4.27' \
      --with-all-dependencies --no-dev --no-interaction
    turnkey-drush updatedb -y
    turnkey-drush cr
    turnkey-drush status --field=drupal-version
    turnkey-composer audit --locked --no-dev

The version command should report 11.4.15. These Composer constraints apply
only to this update. For a customized site or a site on another Drupal
branch, use its normal deployment workflow and select the fixed version
listed in the `Drupal security advisory`_.

If JSON:API or GraphQL was enabled before the update, follow the `Drupal
Security Team's remediation guidance`_. Update any installed GraphQL module,
review logs for possible disclosure and rotate secrets that may have been
exposed. If you must defer the update, Drupal advises uninstalling JSON:API
temporarily where feasible.

Routine updates
~~~~~~~~~~~~~~~

It is possible to check for and install updates from the Drupal Admin
UI:: **Admin > Reports > Available Updates**

Updates for Drupal Core often need to be done via commandline. For full
details, please consult the `Drupal Upgrade docs`_, we recommend using
`Composer to update from the commandline`_ (via turnkey-composer_)::

    cd /var/www/drupal10
    turnkey-composer update "drupal/core-*" --with-all-dependencies
    turnkey-drush updatedb -y
    turnkey-drush cr

Modules can be updated like this, e.g. ctools::

    turnkey-composer update drupal/ctools
    turnkey-drush updatedb -y
    turnkey-drush cr

We also recommend that you  subscribe to the drupal.org security
newsletter (create a user account on drupal.org and within your drupal.org
profile:: **Edit > My newsletter** tab).

Upgrading an existing Drupal 10 site
-----------------------------------

Back up the database, site files and Composer project before upgrading, and
test the upgrade on a copy of the site. Drupal requires version 10.3 or later
and compatible modules and themes before upgrading to Drupal 11. Follow the
`Drupal 10 to 11 upgrade guide`_ for the dependency and database updates.
The new appliance uses the existing ``/var/www/drupal10`` path; upgrading a
site is a separate, supervised operation.


Credentials *(passwords set at first boot)*
-------------------------------------------

-  Webmin, SSH, MySQL: username **root**
-  Adminer: username **adminer**
-  Drupal 11: username **admin**

.. _Drupal: https://drupal.org
.. _TurnKey Core: https://www.turnkeylinux.org/core
.. _composer: https://getcomposer.org/
.. _drush: https://www.drush.org/
.. _turnkey-composer: https://github.com/turnkeylinux/common/blob/master/overlays/composer/usr/local/bin/turnkey-composer
.. _Security Alerts: https://www.turnkeylinux.org/docs/automatic-security-alerts
.. _Drupal update documentation: https://www.drupal.org/docs/updating-drupal
.. _Field group: https://www.drupal.org/project/field_group
.. _Google analytics: https://www.drupal.org/project/google_analytics
.. _Honeypot: https://www.drupal.org/project/honeypot
.. _Imce: https://drupal.org/project/imce
.. _PathAuto: https://drupal.org/project/pathauto
.. _Token: https://drupal.org/project/token
.. _Adminer: https://www.adminer.org
.. _Drupal Upgrade docs: https://www.drupal.org/docs/updating-drupal
.. _Drupal 10 to 11 upgrade guide: https://www.drupal.org/docs/upgrading-drupal/upgrading-drupal/how-to-upgrade-from-drupal-10-to-drupal-11
.. _Composer to update from the commandline: https://www.drupal.org/docs/updating-drupal/updating-drupal-core-via-composer
.. _Drupal security advisory: https://classic.drupal.org/sa-core-2026-020
.. _Drupal Security Team's remediation guidance: https://classic.drupal.org/psa-2026-12-21
