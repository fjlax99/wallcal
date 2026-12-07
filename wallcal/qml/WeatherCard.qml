import QtQuick

// Compact weather window (secondary to the main panels).
Rectangle {
    id: card
    property real s: 1
    property var w: ({})
    radius: 30 * s
    color: "#D8F0F5"

    Item {
        anchors.fill: parent
        anchors.margins: 18 * card.s
        visible: card.w.loaded === true

        Text {
            id: icon
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: -8 * card.s
            text: card.w.icon || ""
            font.pixelSize: 56 * card.s
        }
        Text {
            id: temp
            anchors.left: icon.right
            anchors.leftMargin: 10 * card.s
            anchors.verticalCenter: icon.verticalCenter
            text: (card.w.temp === null || card.w.temp === undefined ? "--" : card.w.temp) + "°"
            font.pixelSize: 62 * card.s
            font.weight: Font.Bold
            color: "#2E2A36"
        }
        Column {
            anchors.left: temp.right
            anchors.leftMargin: 16 * card.s
            anchors.right: parent.right
            anchors.verticalCenter: icon.verticalCenter
            spacing: 2 * card.s
            Text {
                width: parent.width
                elide: Text.ElideRight
                text: card.w.desc || ""
                font.pixelSize: 23 * card.s
                font.weight: Font.DemiBold
                color: "#2E2A36"
            }
            Text {
                text: "H " + card.w.high + "°  L " + card.w.low + "°"
                font.pixelSize: 23 * card.s
                color: "#3E5D66"
            }
            Text {
                text: "💧 " + (card.w.rain === null || card.w.rain === undefined ? "--" : card.w.rain) + "%"
                font.pixelSize: 23 * card.s
                color: "#3E5D66"
            }
        }
        Text {
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.bottomMargin: -6 * card.s
            text: card.w.updated || ""
            font.pixelSize: 15 * card.s
            color: card.w.stale ? "#B5475C" : "#6F8D94"
        }
    }
    Column {
        anchors.centerIn: parent
        width: parent.width - 36 * card.s
        visible: card.w.loaded !== true
        spacing: 4 * card.s
        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: "🌤️"
            font.pixelSize: 40 * card.s
        }
        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            maximumLineCount: 2
            elide: Text.ElideRight
            text: !card.w.configured ? "Set your ZIP code on the phone page"
                  : (card.w.error ? "Weather unavailable" : "Loading weather…")
            font.pixelSize: 20 * card.s
            color: "#3E5D66"
        }
    }
}
