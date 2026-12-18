#!/bin/bash

git config --global user.email "$ACTION_USER_EMAIL"
git config --global user.name "$ACTION_USER_NAME"
git clone --single-branch --branch master "https://hcayless:$API_TOKEN@github.com/ProjectJaraid/projectjaraid.github.io.git" /opt/projectjaraid

echo "Pre-process master file for publication with CETEIcean and save as HTML"
saxon -s:tei/jaraid_master.TEIP5.xml -xsl:xslt/make-CETEIcean.xsl outfile=chrono
saxon -s:tei/jaraid_master.TEIP5.xml -xsl:xslt/make-CETEIcean.xsl outfile=fihris

echo "Build the data files of the website (data/*.json)"
python3 tools/build_site_data.py tei/jaraid_master.TEIP5.xml authority-files/jaraid_authority-file.TEIP5.xml /opt/projectjaraid/data "$GITHUB_SHA" || echo "WARNING: building data/*.json failed; the 2020 pages are still updated"

cd /opt/projectjaraid
git add data
git commit -am "Update from jaraid_source, commit $GITHUB_SHA."
git push origin master
