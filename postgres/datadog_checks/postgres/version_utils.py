# (C) Datadog, Inc. 2019-present
# All rights reserved
# Licensed under Simplified BSD License (see LICENSE)
import re

from packaging.version import InvalidVersion, Version

from datadog_checks.base.log import get_check_logger

RDS_VERSION_PATTERN = re.compile(r'(\d+\.\d+)-rds\.(\d+)')
VERSION_SPLIT_PATTERN = re.compile(r'[ _]')
DEV_VERSION_PATTERN = re.compile(r'(\d+)([a-zA-Z]+)(\d+)')

PRE_RELEASE_NAMES = {'a': 'alpha', 'b': 'beta', 'rc': 'rc'}

V8_3 = Version("8.3.0")
V9 = Version("9.0.0")
V9_1 = Version("9.1.0")
V9_2 = Version("9.2.0")
V9_4 = Version("9.4.0")
V9_6 = Version("9.6.0")
V10 = Version("10.0.0")
V11 = Version("11.0.0")
V12 = Version("12.0.0")
V13 = Version("13.0.0")
V14 = Version("14.0.0")
V15 = Version("15.0.0")
V16 = Version("16.0.0")
V17 = Version("17.0.0")
V18 = Version("18.0.0")
V19 = Version("19.0.0")


class VersionUtils(object):
    def __init__(self):
        self.log = get_check_logger()
        self._is_aurora = None

    @staticmethod
    def get_raw_version(db):
        with db as conn:
            with conn.cursor() as cursor:
                cursor.execute('SHOW SERVER_VERSION;')
                raw_version = cursor.fetchone()[0]
                return raw_version

    def is_aurora(self, db):
        if self._is_aurora is not None:
            return self._is_aurora
        with db as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT 1 FROM pg_available_extension_versions "
                    "WHERE name ILIKE '%aurora%' OR comment ILIKE '%aurora%' "
                    "LIMIT 1;"
                )
                if cursor.fetchone():
                    # This query will pollute PG logs in non aurora versions,
                    # but is the only reliable way to detect aurora.
                    # Since we found aurora extensions, this should exist.
                    try:
                        cursor.execute('select AURORA_VERSION();')
                        self._is_aurora = True
                        return self._is_aurora
                    except Exception as e:
                        self.log.debug(
                            "Captured exception %s while determining if the DB is aurora. Assuming is not", str(e)
                        )
                self._is_aurora = False
                return self._is_aurora

    @staticmethod
    def parse_version(raw_version):
        # Distributions and editions append a suffix, e.g. `16.2 (Debian 16.2-1.pgdg120+2)` or `12.3_TDE_1.0`.
        version = VERSION_SPLIT_PATTERN.split(raw_version)[0]
        # RDS changes the version format when the version switches to EOL.
        # Example: 11.22-rds.20241121.
        if match := RDS_VERSION_PATTERN.match(version):
            version = '{}.{}'.format(*match.groups())
        try:
            return Version(version)
        except InvalidVersion:
            # Development builds may use labels PEP 440 does not know, e.g. `11nightly3`.
            if match := DEV_VERSION_PATTERN.match(version):
                return Version('{}.0.0.dev{}+{}'.format(match.group(1), match.group(3), match.group(2)))
            raise Exception("Cannot determine which version is {}".format(raw_version)) from None

    @staticmethod
    def transform_version(raw_version, options=None):
        """
        :param raw_version: raw version in str format
        :param options: keyword arguments to pass to any defined transformer
        """
        version = VersionUtils.parse_version(raw_version)
        transformed = {
            'version.major': str(version.major),
            'version.minor': str(version.minor),
            'version.patch': str(version.micro),
            'version.raw': raw_version,
            'version.scheme': 'semver',
        }
        if version.pre:
            phase, number = version.pre
            transformed['version.release'] = '{}.{}'.format(PRE_RELEASE_NAMES.get(phase, phase), number)
        elif version.dev is not None:
            transformed['version.release'] = '{}.{}'.format(version.local, version.dev)
        return transformed
