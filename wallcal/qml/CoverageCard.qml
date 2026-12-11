import QtQuick

// Bid coverage: for each open bid, who has sent pricing, the latest addendum and the RFI deadline.
// A bid due within a week with no quotes yet is marked "No quotes" in red.
Card {
    id: card
    property var items: []
    property real rowH: 74 * s
    title: "Bid coverage"
    color: "#E6ECE8"

    readonly property int fit: Math.max(1, Math.floor(body.height / rowH))
    readonly property int showCount: items.length <= fit ? items.length : fit - 1
    readonly property int hidden: items.length - showCount

    function barColor(u) { return u === "red" ? "#B86262" : (u === "amber" ? "#C49A55" : "#A9B4C4") }

    EmptyState {
        s: card.s
        visible: card.items.length === 0
        headline: "No open bids"
    }

    Column {
        width: parent.width
        Repeater {
            model: card.items.slice(0, card.showCount)
            Item {
                width: parent.width
                height: card.rowH
                Rectangle {
                    id: bar
                    width: 7 * card.s
                    height: parent.height - 16 * card.s
                    anchors.verticalCenter: parent.verticalCenter
                    radius: width / 2
                    color: card.barColor(modelData.urgency)
                }
                // line 1: project · quote count
                Text {
                    id: count
                    anchors.right: parent.right
                    y: 6 * card.s
                    text: modelData.count ? modelData.count + (modelData.count === 1 ? " quote" : " quotes")
                                          : (modelData.needs ? "No quotes" : "No quotes yet")
                    font.pixelSize: 24 * card.s
                    font.weight: modelData.count || modelData.needs ? Font.Bold : Font.Normal
                    color: modelData.count ? "#3F6B52" : (modelData.needs ? "#A34F4F" : "#8A938E")
                }
                Text {
                    anchors.left: bar.right
                    anchors.leftMargin: 14 * card.s
                    anchors.right: count.left
                    anchors.rightMargin: 12 * card.s
                    y: 4 * card.s
                    elide: Text.ElideRight
                    text: modelData.project + "  "
                    font.pixelSize: 27 * card.s
                    font.weight: Font.DemiBold
                    color: "#2E2A36"
                    Text {
                        anchors.left: parent.left
                        anchors.leftMargin: parent.implicitWidth
                        anchors.baseline: parent.baseline
                        visible: parent.implicitWidth < parent.width - 40 * card.s
                        text: modelData.due
                        font.pixelSize: 21 * card.s
                        color: "#7E8A83"
                    }
                }
                // line 2: who quoted · addendum · RFIs
                Text {
                    id: facts
                    anchors.right: parent.right
                    y: 40 * card.s
                    text: [modelData.addendum ? "Add. " + modelData.addendum : "", modelData.rfi]
                          .filter(function(x) { return x !== ""; }).join("  ·  ")
                    font.pixelSize: 21 * card.s
                    color: "#66706A"
                }
                Text {
                    anchors.left: bar.right
                    anchors.leftMargin: 14 * card.s
                    anchors.right: facts.left
                    anchors.rightMargin: 12 * card.s
                    y: 40 * card.s
                    elide: Text.ElideRight
                    text: modelData.from.length ? modelData.from.join(", ") : "—"
                    font.pixelSize: 21 * card.s
                    color: "#4E5A53"
                }
            }
        }
        Text {
            visible: card.hidden > 0
            height: 40 * card.s
            verticalAlignment: Text.AlignVCenter
            text: "+ " + card.hidden + " more"
            font.pixelSize: 22 * card.s
            color: "#55695E"
        }
    }
}
