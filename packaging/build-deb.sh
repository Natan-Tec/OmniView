#!/bin/sh
set -e
VER=0.1.0
R=build/omniview_${VER}_all
rm -rf build
mkdir -p $R/DEBIAN $R/usr/share/omniview $R/usr/share/applications $R/usr/bin
install -m644 omniview.py m3u.py $R/usr/share/omniview/
printf '#!/bin/sh\nexec python3 /usr/share/omniview/omniview.py "$@"\n' > $R/usr/bin/omniview
chmod 755 $R/usr/bin/omniview
install -m644 packaging/omniview.desktop $R/usr/share/applications/
cat > $R/DEBIAN/control <<FIM
Package: omniview
Version: $VER
Architecture: all
Maintainer: Natan-Tec <Natan-Tec@users.noreply.github.com>
Depends: python3, python3-pyqt6, python3-mpv, qt6-image-formats-plugins, libxcb-cursor0
Section: video
Priority: optional
Description: Player de video, audio e M3U e visualizador de fotos
FIM
dpkg-deb --root-owner-group --build $R
