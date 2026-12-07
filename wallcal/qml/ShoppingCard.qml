import QtQuick

Card {
    id: card
    property var info: ({})
    property var items: info.items || []
    property real rowH: 64 * s
    title: "Shopping List"
    color: "#FFF1C4"
    note: info.updated || ""
    noteWarn: !!info.stale

    property int maxRows: Math.max(1, Math.floor(body.height / rowH))
    property int overflow: items.length > maxRows ? items.length - (maxRows - 1) : 0

    EmptyState {
        s: card.s
        visible: card.items.length === 0
        emoji: !card.info.configured ? "🛒" : (card.info.loaded ? "✨" : (card.info.error ? "⚠️" : "🛒"))
        headline: !card.info.configured ? "Connect Todoist"
                  : (card.info.loaded ? "Shopping list is empty"
                  : (card.info.error ? "Can't load the list" : "Loading…"))
        detail: !card.info.configured ? "Add your Todoist token on the phone setup page"
                : (card.info.loaded ? "Say “Alexa, ask Your Mom to add bananas”"
                : (card.info.error || ""))
    }
    Column {
        width: parent.width
        Repeater {
            model: card.overflow > 0 ? card.items.slice(0, card.maxRows - 1) : card.items
            Item {
                width: parent.width
                height: card.rowH
                Rectangle {
                    id: box
                    x: modelData.indent * 34 * card.s
                    width: 30 * card.s
                    height: width
                    radius: width / 2
                    anchors.verticalCenter: parent.verticalCenter
                    color: "transparent"
                    border.width: 3 * card.s
                    border.color: "#D9AE3A"
                }
                Text {
                    anchors.left: box.right
                    anchors.leftMargin: 18 * card.s
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    text: modelData.text
                    elide: Text.ElideRight
                    font.pixelSize: 32 * card.s
                    color: "#2E2A36"
                }
            }
        }
        Text {
            visible: card.overflow > 0
            height: card.rowH
            verticalAlignment: Text.AlignVCenter
            leftPadding: 48 * card.s
            text: "+ " + card.overflow + " more"
            font.pixelSize: 28 * card.s
            font.weight: Font.DemiBold
            color: "#9A7A1E"
        }
    }
}
