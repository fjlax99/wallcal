import QtQuick

// Slim row of the next 2-3 countdowns.
Rectangle {
    id: card
    property real s: 1
    property var items: []
    readonly property bool roomy: height > 130 * s   // taller strip: names may wrap to 2 lines
    radius: 30 * s
    color: "#FBE1EA"

    Text {
        id: hourglass
        x: 24 * card.s
        anchors.verticalCenter: parent.verticalCenter
        text: "⏳"
        font.pixelSize: 40 * card.s
    }
    Text {
        anchors.left: hourglass.right
        anchors.leftMargin: 16 * card.s
        anchors.right: parent.right
        anchors.rightMargin: 24 * card.s
        anchors.verticalCenter: parent.verticalCenter
        visible: card.items.length === 0
        wrapMode: Text.WordWrap
        text: "No countdowns yet. Add #countdown to an event's title or description."
        font.pixelSize: 25 * card.s
        color: "#8A4B63"
    }
    Row {
        id: row
        anchors.left: hourglass.right
        anchors.leftMargin: 12 * card.s
        anchors.right: parent.right
        anchors.rightMargin: 12 * card.s
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        Repeater {
            model: card.items
            Item {
                width: row.width / card.items.length
                height: row.height
                Rectangle {  // divider between countdowns
                    visible: index > 0
                    width: 2 * card.s
                    height: parent.height * 0.55
                    anchors.verticalCenter: parent.verticalCenter
                    color: "#EFC0D0"
                }
                Text {
                    id: big
                    x: 18 * card.s
                    anchors.verticalCenter: parent.verticalCenter
                    text: modelData.days === 0 ? "Today!" : modelData.days
                    font.pixelSize: (modelData.days === 0 ? 34 : 50) * card.s
                    font.weight: Font.Bold
                    color: "#C2416E"
                }
                Column {
                    anchors.left: big.right
                    anchors.leftMargin: 12 * card.s
                    anchors.right: parent.right
                    anchors.rightMargin: 10 * card.s
                    anchors.verticalCenter: parent.verticalCenter
                    Text {
                        visible: modelData.days !== 0
                        text: modelData.days === 1 ? "day until" : "days until"
                        font.pixelSize: 19 * card.s
                        color: "#8A4B63"
                    }
                    Text {
                        width: parent.width
                        elide: Text.ElideRight
                        maximumLineCount: (modelData.days === 0 || card.roomy) ? 2 : 1
                        wrapMode: Text.WordWrap
                        text: modelData.title
                        font.pixelSize: (card.roomy ? 23 : 25) * card.s
                        lineHeight: 0.95
                        font.weight: Font.DemiBold
                        color: "#2E2A36"
                    }
                }
            }
        }
    }
}
