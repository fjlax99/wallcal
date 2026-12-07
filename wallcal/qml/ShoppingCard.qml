import QtQuick

Card {
    id: card
    property var info: ({})
    property var items: info.items || []
    // Shorter rows when the card is short (landscape), so more items fit
    property bool compact: body.height < 320 * s
    property real rowH: (compact ? 54 : 64) * s
    title: "Shopping List"
    color: "#FFF1C4"
    note: info.updated || ""
    noteWarn: !!info.stale

    // Wide, short card -> two columns of items
    property int cols: body.width > 560 * s ? 2 : 1
    property int maxRows: Math.max(1, Math.floor(body.height / rowH))
    property int capacity: maxRows * cols
    property int overflow: items.length > capacity ? items.length - (capacity - 1) : 0
    property var shown: overflow > 0
        ? items.slice(0, capacity - 1).concat([{ text: "+ " + overflow + " more", indent: 0, more: true }])
        : items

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
    Grid {
        id: grid
        width: parent.width
        columns: card.cols
        rows: card.maxRows
        flow: Grid.TopToBottom
        columnSpacing: 28 * card.s
        Repeater {
            model: card.shown
            Item {
                width: (grid.width - grid.columnSpacing * (card.cols - 1)) / card.cols
                height: card.rowH
                Rectangle {
                    id: box
                    visible: !modelData.more
                    x: modelData.indent * 34 * card.s
                    width: (card.compact ? 27 : 30) * card.s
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
                    font.pixelSize: (modelData.more ? 27 : (card.compact ? 30 : 32)) * card.s
                    font.weight: modelData.more ? Font.DemiBold : Font.Normal
                    color: modelData.more ? "#9A7A1E" : "#2E2A36"
                }
            }
        }
    }
}
