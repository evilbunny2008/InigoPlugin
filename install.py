# installer for the inigo template.
#
# 24th of Mar 2026

import configobj
import os
import stat
import weeutil.weeutil
import weewx

from weecfg.extension import ExtensionInstaller
from weeutil.config import conditional_merge

VERSION="2.1.16"

InigoDataConfig = {
    "skin": "Inigo-Data",
    "enable": "True",
}

InigoDictsConfig = {
    "skin": "Inigo-Dicts",
    "enable": "True",
    "report_timing": "@yearly,@createIfMissing",
}

InigoLastConfig = {
    "skin": "Inigo-Last",
    "enable": "True",
    "report_timing": "@daily,@createIfMissing",
}

InigoReportConfigs = {
    "Inigo-Data": InigoDataConfig,
    "Inigo-Dicts": InigoDictsConfig,
    "Inigo-Last": InigoLastConfig,
}


def loader():

    return InigoInstaller()

def fatal_error(error_str):

    print()
    print(error_str)
    print()
    print()
    raise weewx.UnsupportedFeature("Fatal Error")

def normalise_report_timing(report_timing):

    # weeWX only strips ",@createIfMissing" when there's no space before it, so drop the spaces around
    # commas, eg a quoted "@yearly, @createIfMissing" would otherwise fail with "Insufficient fields"
    if not isinstance(report_timing, str):
        report_timing = ",".join(report_timing)

    return ",".join(part.strip() for part in report_timing.split(","))

def is_integer(s):

    try:
        int(s)
        return True
    except (ValueError, TypeError) as e:
        return False

class InigoInstaller(ExtensionInstaller):

    def __init__(self):

        config_dict = {
        }

        self.metric = True
        self.rainInInches = False
        self.since_hour = -1
        self.private_dir = None

        super(InigoInstaller, self).__init__(
            version=VERSION,
            name="Inigo",
            description="A skin to feed data to weeWx app",
            author="John Smith",
            author_email="deltafoxtrot256+InigoPlugin@gmail.com",
            data_services="user.inigo.InigoService",
            config={
                "StdReport": InigoReportConfigs
            },
            files=[
                ("bin/user",
                ["bin/user/inigo.py",
                 "bin/user/xstats.py"]),
                ("skins/Inigo-Data",
                ["skins/Inigo-Data/inigo-data.json.tmpl",
                 "skins/Inigo-Data/skin.conf"]),
                ("skins/Inigo-Dicts",
                ["skins/Inigo-Dicts/inigo-dicts.json.tmpl",
                 "skins/Inigo-Dicts/skin.conf"]),
                ("skins/Inigo-Last",
                ["skins/Inigo-Last/inigo-last.json.tmpl",
                 "skins/Inigo-Last/skin.conf"]),
            ]
        )

    def process_args(self, args):

        args_iter = iter(args)

        for arg in args_iter:

            if arg == "--since-hour":

                arg = next(args_iter, "-1")

                if arg != "-1":
                    if is_integer(arg):

                        self.since_hour = int(arg)

                        if not 0 <= self.since_hour <= 23:
                            fatal_error(f"'{self.since_hour}' isn't valid hour, you need to specify a number between 0 and 23 or leave unset to keep the current setting")

                    else:
                        fatal_error(f"{arg} isn't valid hour, you need to specify a number between 0 and 23 or leave unset to keep the current setting")

            elif arg == "--private-dir":

                arg = next(args_iter, "").strip().strip("/")

                if arg == "" or arg.startswith(".") or ".." in arg.split("/"):
                    fatal_error(f"'{arg}' isn't a valid directory, you need to specify a sub-directory of HTML_ROOT, eg --private-dir private")

                self.private_dir = arg

    def configure(self, engine):

        if engine.config_dict is None:
            fatal_error("engine.config_dict is None, can't continue...")

        try:
            import numpy as np
            np.array([1.0, 2.0, 3.0])
            del np
        except (ImportError, Exception):
            fatal_error("The numpy python module wasn't detected, this is required to detect peak daily temperature in real time.\n\n"\
                        "Please view this wiki page for installation details: https://github.com/evilbunny2008/InigoPlugin/blob/main/README.md")

        stdreport_dict = engine.config_dict.get("StdReport", None)
        if stdreport_dict is None:
            fatal_error("StdReport is None, can't continue...")

        data_dir = engine.config_dict.get("WEEWX_ROOT", None)
        if data_dir is None or not os.path.isdir(data_dir):
            fatal_error("Failed to determine where to store Inigo cache files, you may need to set WEEWX_ROOT in weewx.conf")

        uid = os.getuid()
        statinfo = os.stat(data_dir)
        data_uid = statinfo.st_uid
        data_gid = statinfo.st_gid

        cache_dir = os.path.join(data_dir, "inigo")

        if os.path.exists(cache_dir) and not os.path.isdir(cache_dir):
            os.remove(cache_dir)

        if not os.path.exists(cache_dir):
            os.makedirs(cache_dir, exist_ok=True)

        if not os.path.exists(cache_dir):
            fatal_error("Failed to create the directory for the InigoService cache files, can't continue...")

        desired_mode = stat.S_IRWXU | stat.S_IRWXG | stat.S_IROTH | stat.S_IXOTH | stat.S_ISGID
        current_mode = os.stat(cache_dir).st_mode

        if current_mode != desired_mode | stat.S_IFDIR:
            os.chmod(cache_dir, desired_mode)

        statinfo = os.stat(cache_dir)
        cache_uid = statinfo.st_uid
        cache_gid = statinfo.st_gid

        if cache_uid != data_uid or cache_gid != data_gid:
            os.chown(cache_dir, data_uid, data_gid)
            for fn in os.listdir(cache_dir):
                os.chown(os.path.join(cache_dir, fn), data_uid, data_gid)

        current_mode = os.stat(cache_dir).st_mode
        statinfo = os.stat(cache_dir)
        cache_uid = statinfo.st_uid
        cache_gid = statinfo.st_gid

        if current_mode != desired_mode | stat.S_IFDIR or cache_uid != data_uid or cache_gid != data_gid:
            fatal_error("Failed to set the correct permissions for the InigoService cache directory, can't continue...")

        old_since_hour = -1
        inigo_dict = stdreport_dict.get("Inigo", None)
        if inigo_dict is not None:
            old_since_hour = int(inigo_dict.get("since_hour", -1))
            del stdreport_dict["Inigo"]

        inigo_data_dict = stdreport_dict.get("Inigo-Data", None)
        if inigo_data_dict is None:
            stdreport_dict["Inigo-Data"] = InigoDataConfig
            inigo_data_dict = stdreport_dict.get("Inigo-Data")

        if "cache_dir" not in inigo_data_dict or inigo_data_dict.get("cache_dir") != cache_dir:
            inigo_data_dict["cache_dir"] = cache_dir

        if "since_hour" not in inigo_data_dict:
            if 0 <= self.since_hour <= 23:
                inigo_data_dict["since_hour"] = self.since_hour
            else:
                inigo_data_dict["since_hour"] = 0

        else:
            tmpsince = int(inigo_data_dict.get("since_hour", old_since_hour))

            if 0 <= self.since_hour <= 23:
                if self.since_hour != tmpsince:
                    inigo_data_dict["since_hour"] = self.since_hour

            elif not 0 <= tmpsince <= 23:
                inigo_data_dict["since_hour"] = 0

        since_hour = int(inigo_data_dict.get("since_hour", 0))

        inigo_dicts_dict = stdreport_dict.get("Inigo-Dicts", None)
        if inigo_dicts_dict is None:
            stdreport_dict["Inigo-Dicts"] = InigoDictsConfig
            inigo_dicts_dict = stdreport_dict.get("Inigo-Dicts")

        if "report_timing" in inigo_dicts_dict:
            inigo_dicts_dict["report_timing"] = normalise_report_timing(inigo_dicts_dict["report_timing"])

        inigo_last_dict = stdreport_dict.get("Inigo-Last", None)
        if inigo_last_dict is None:
            stdreport_dict["Inigo-Last"] = InigoLastConfig
            inigo_last_dict = stdreport_dict.get("Inigo-Last")

        inigo_last_dict["since_hour"] = since_hour

        # Inigo-Last runs at midnight for everything, and again at since_hour once yesterday's rain is complete
        report_timing = normalise_report_timing(inigo_last_dict.get("report_timing", ""))

        if report_timing in ("", "@daily,@createIfMissing") or report_timing.startswith("0 0,"):
            if since_hour == 0:
                inigo_last_dict["report_timing"] = "@daily,@createIfMissing"
            else:
                inigo_last_dict["report_timing"] = f"0 0,{since_hour} * * *,@createIfMissing"

        elif report_timing != "":
            inigo_last_dict["report_timing"] = report_timing

        # Optionally generate a second, password protected, copy of the reports that includes indoor readings.
        # The public copy then leaves indoor readings out. Once set up, upgrades keep the existing settings.
        private_reports = {
            "Inigo-Data-Private": ("Inigo-Data", inigo_data_dict),
            "Inigo-Dicts-Private": ("Inigo-Dicts", inigo_dicts_dict),
            "Inigo-Last-Private": ("Inigo-Last", inigo_last_dict),
        }

        has_private = any(name in stdreport_dict for name in private_reports)

        if self.private_dir is not None or has_private:

            for name, (skin, public_dict) in private_reports.items():

                private_dict = stdreport_dict.get(name, None)
                if private_dict is None:
                    stdreport_dict[name] = {"skin": skin, "enable": "True"}
                    private_dict = stdreport_dict.get(name)

                if self.private_dir is not None:
                    html_root = public_dict.get("HTML_ROOT", stdreport_dict.get("HTML_ROOT", "public_html"))
                    private_dict["HTML_ROOT"] = os.path.join(html_root, self.private_dir)
                elif "HTML_ROOT" not in private_dict:
                    html_root = public_dict.get("HTML_ROOT", stdreport_dict.get("HTML_ROOT", "public_html"))
                    private_dict["HTML_ROOT"] = os.path.join(html_root, "private")

                private_dict["skin"] = skin
                private_dict["include_indoor"] = "True"
                public_dict["include_indoor"] = "False"

                for key in ("since_hour", "cache_dir", "report_timing"):
                    if key in public_dict:
                        private_dict[key] = public_dict[key]

        if engine.dry_run:
            engine.printer.out(engine.config_dict)
            engine.printer.out("-" * 72)
            return False

        return True
