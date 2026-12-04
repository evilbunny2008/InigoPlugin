## What is the Inigo Plugin?

The Inigo plugin for [WeeWX](https://WeeWX.com) was created to feed current conditions and past statistics from WeeWX weather station software into the [WeeWX Weather App](https://play.google.com/store/apps/details?id=com.odiousapps.weewxweather).

## Preparing WeeWX

Before you can use the app, you need to add this plugin to WeeWX. To find out more about setting up and running WeeWX, you can find more details on the [WeeWX website](https://weewx.com/downloads/).


## Peak Temperature Detection

It's surprisingly difficult to calculate when the daily peak temperature has been reached in real time, as passing clouds and other weather phenomenon can temporarily cause the temperatures to decrease before increasing again and given the right set of circumstances this can prematurely trigger notifications in the app.

A possible way to detect peak daily temperature in real time is by using a [z-score algorithm](https://stackoverflow.com/questions/22583391/peak-signal-detection-in-realtime-timeseries-data/56451135#56451135) and to supply temperature data from loop packets to the algorithm.

The peak detection algorithm requires the numpy Python module, to install numpy do one of the following:

```
sudo apt update
sudo apt -y install python3-numpy
```

or for pip installs

```
pip install numpy
```

## How to Install the InigoPlugin on WeeWX 5.3 or above

### Install with rain reset at midnight or when updating

```
sudo weectl extension install --yes https://github.com/evilbunny2008/InigoPlugin/archive/main.zip
```

### Install with the rain reset at 9am

Historically rainfall in Australia was given to 9am, so it's useful for comparison reasons to be able to display rain records matching time of day with the old [Bureau of Meteorology](https://reg.bom.gov.au) website.

WeeWX 5.3 allows command line arguments to be passed to extension installation scripts, so to use a different time of day use the --since-hour command line argument on first install with an hour between 0 and 23, otherwise midnight will be used.

```
sudo weectl extension install --yes https://github.com/evilbunny2008/InigoPlugin/archive/main.zip --since-hour 9
```

### Non system package installs

If WeeWX was installed using pip you will need to use full paths for both weectl and the weewx.conf file.

```
sudo /opt/weewx/weewx-venv/bin/weectl extension install --yes --config /opt/weewx/weewx-data/weewx.conf https://github.com/evilbunny2008/InigoPlugin/archive/main.zip 
```

### Install with a public copy and a password protected copy with indoor readings

Use the --private-dir command line argument to generate a second set of JSON files in a sub-directory of HTML_ROOT. The private copy includes inTemp and inHumidity and the public copy leaves them out. Once set up, later upgrades keep the private reports, you don't need to pass --private-dir again.

```
sudo weectl extension install --yes https://github.com/evilbunny2008/InigoPlugin/archive/main.zip --private-dir private
```

This adds Inigo-Data-Private, Inigo-Dicts-Private and Inigo-Last-Private to [StdReport] in weewx.conf, and sets include_indoor in each Inigo report. You can also set include_indoor = True or False by hand on any Inigo report.

WeeWX can't add a login by itself, so set up password protection on the web server. For example, with nginx:

```
sudo htpasswd -c /etc/nginx/inigo.htpasswd yourusername

location /weewx/private/ {
    auth_basic "Inigo";
    auth_basic_user_file /etc/nginx/inigo.htpasswd;
}
```

or, with Apache, put a .htaccess file in the private directory (needs AllowOverride AuthConfig):

```
AuthType Basic
AuthName "Inigo"
AuthUserFile /etc/apache2/inigo.htpasswd
Require valid-user
```

Only serve the private copy over https, because basic auth sends the password with every request. Uninstalling the extension doesn't remove the *-Private reports from weewx.conf, so remove those by hand.

## Installing the Skyfield almanac WeeWX extension (optional)

If you would like to see next moon rise/set in the app, you need to install the Skyfield extension

```
sudo apt update
sudo apt -y install python3-pandas python3-skyfield
sudo weectl extension install --yes https://github.com/roe-dl/weewx-skyfield-almanac/archive/main.zip
```

or

```
pip install pandas skyfield
```

## Restarting WeeWX

You need to restart WeeWX to make the above changes work.

```
sudo systemctl restart weewx
```

## Manually generating the Inigo-Dicts report

To reduce the amount of data downloaded by the app the data needed has been split into 2 files, with obseration groups, labels and formatting put in a second template because that data rarely changes and makes no sense generating and distributing it for every report cycle.

