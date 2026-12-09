import QtQuick

// First-run screen: shown until settings are saved from the phone page.
Rectangle {
    id: overlay
    property real s: 1
    color: "#FBF7F2"

    Column {
        anchors.centerIn: parent
        width: parent.width - 160 * overlay.s
        spacing: 34 * overlay.s

        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: "👋"
            font.pixelSize: 110 * overlay.s
        }
        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            text: "Let's set up your wall display"
            font.pixelSize: 64 * overlay.s
            font.weight: Font.Bold
            color: "#2E2A36"
        }
        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            text: backend.setupUrl
                  ? "On your phone, connect to the same Wi-Fi as this screen, then point the camera at this code."
                  : "Waiting for a network connection… Make sure the Pi is on your Wi-Fi."
            font.pixelSize: 34 * overlay.s
            color: "#5C566B"
        }
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: backend.qrSource !== ""
            width: 560 * overlay.s
            height: width
            radius: 40 * overlay.s
            color: "white"
            Image {
                anchors.centerIn: parent
                width: parent.width - 60 * overlay.s
                height: width
                source: backend.qrSource
                cache: false
                smooth: false
            }
        }
        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            visible: backend.setupUrl !== ""
            text: "Or type this address in your phone's browser:"
            font.pixelSize: 30 * overlay.s
            color: "#5C566B"
        }
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: backend.setupUrl !== ""
            width: urlText.implicitWidth + 80 * overlay.s
            height: urlText.implicitHeight + 36 * overlay.s
            radius: height / 2
            color: "#DCEBFB"
            Text {
                id: urlText
                anchors.centerIn: parent
                text: backend.setupUrl
                font.pixelSize: 50 * overlay.s
                font.weight: Font.Bold
                color: "#2B5FA8"
            }
        }
    }
}
