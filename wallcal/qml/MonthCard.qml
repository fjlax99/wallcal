import QtQuick

Card {
    id: card
    property var month: ({})
    property var weeks: month.weeks || []
    title: month.title || ""
    color: "#DCEBFB"

    Row {
        id: weekdayRow
        width: parent.width
        height: 40 * card.s
        Repeater {
            model: card.month.weekdays || []
            Text {
                width: weekdayRow.width / 7
                horizontalAlignment: Text.AlignHCenter
                text: modelData
                font.pixelSize: 24 * card.s
                font.weight: Font.Bold
                color: "#6C7A96"
            }
        }
    }
    Column {
        id: grid
        anchors.top: weekdayRow.bottom
        anchors.topMargin: 4 * card.s
        anchors.bottom: parent.bottom
        width: parent.width
        Repeater {
            model: card.weeks
            Row {
                property var week: modelData
                width: grid.width
                height: grid.height / Math.max(1, card.weeks.length)
                Repeater {
                    model: week
                    Item {
                        width: grid.width / 7
                        height: parent.height
                        opacity: modelData.in_month ? (modelData.past ? 0.55 : 1) : 0.28
                        Rectangle {
                            id: todayDot
                            width: 58 * card.s
                            height: width
                            radius: width / 2
                            anchors.horizontalCenter: parent.horizontalCenter
                            y: 2 * card.s
                            color: modelData.today ? "#3D7BD9" : "transparent"
                        }
                        Text {
                            anchors.centerIn: todayDot
                            text: modelData.day
                            font.pixelSize: 30 * card.s
                            font.weight: modelData.today ? Font.Bold : Font.Medium
                            color: modelData.today ? "white" : "#2E2A36"
                        }
                        Row {
                            anchors.horizontalCenter: parent.horizontalCenter
                            anchors.top: todayDot.bottom
                            anchors.topMargin: 4 * card.s
                            spacing: 5 * card.s
                            Repeater {
                                model: modelData.dots
                                Rectangle {
                                    width: 11 * card.s
                                    height: width
                                    radius: width / 2
                                    color: modelData
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
