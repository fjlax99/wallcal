import QtQuick

// "Coming up": the next several days, as its own tall card (landscape layout).
Card {
    id: card
    property var days: []
    property int perDay: 4          // events shown per day before "+ N more"
    title: "Coming up"
    color: "#E3F1E4"

    Column {
        id: col
        width: parent.width
        height: parent.height
        spacing: 18 * card.s
        Repeater {
            model: card.days
            Column {
                id: dayBlock
                width: col.width
                spacing: 4 * card.s
                // Hide a day that would be cut off at the bottom (no half-days).
                opacity: (y + height <= col.height) ? 1 : 0
                property var evs: modelData.events
                property int shown: evs.length > card.perDay ? card.perDay - 1 : evs.length

                Row {
                    spacing: 10 * card.s
                    Text {
                        text: modelData.label
                        font.pixelSize: 28 * card.s
                        font.weight: Font.Bold
                        color: "#2F6B45"
                    }
                    Text {
                        anchors.baseline: parent.children[0].baseline
                        text: modelData.date
                        font.pixelSize: 24 * card.s
                        color: "#5E8A6C"
                    }
                }
                Text {
                    visible: dayBlock.evs.length === 0
                    text: "Nothing planned"
                    font.pixelSize: 25 * card.s
                    color: "#7E9A86"
                }
                Repeater {
                    model: dayBlock.evs.slice(0, dayBlock.shown)
                    Item {
                        width: col.width
                        height: 40 * card.s
                        Rectangle {
                            id: dot
                            width: 13 * card.s; height: width; radius: width / 2
                            anchors.verticalCenter: parent.verticalCenter
                            color: modelData.color
                        }
                        Text {
                            id: t
                            anchors.left: dot.right
                            anchors.leftMargin: 12 * card.s
                            anchors.verticalCenter: parent.verticalCenter
                            width: 118 * card.s
                            text: modelData.all_day ? "All day" : modelData.time
                            elide: Text.ElideRight
                            font.pixelSize: 23 * card.s
                            font.weight: Font.DemiBold
                            color: "#5E8A6C"
                        }
                        Text {
                            anchors.left: t.right
                            anchors.leftMargin: 8 * card.s
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            text: modelData.title
                            elide: Text.ElideRight
                            font.pixelSize: 27 * card.s
                            color: "#2E2A36"
                        }
                    }
                }
                Text {
                    visible: dayBlock.evs.length > card.perDay
                    leftPadding: 25 * card.s
                    text: "+ " + (dayBlock.evs.length - dayBlock.shown) + " more"
                    font.pixelSize: 23 * card.s
                    font.weight: Font.DemiBold
                    color: "#2F6B45"
                }
            }
        }
    }
}
