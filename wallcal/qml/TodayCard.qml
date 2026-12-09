import QtQuick

Card {
    id: card
    property var events: []
    property var upcoming: []
    property bool configured: true
    property bool loaded: true
    property string errorText: ""
    readonly property bool unreachable: configured && !loaded && errorText !== ""
    property real rowH: 70 * s
    property bool showUpcoming: true   // false when "Coming up" has its own card
    property bool dropPastWhenFull: false  // work mode: hide finished meetings if space is short
    title: "Today"
    color: "#E8E1FA"

    // ---- today's events (top) ----
    Item {
        id: todayArea
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: card.showUpcoming ? divider.top : parent.bottom
        anchors.bottomMargin: card.showUpcoming ? 14 * card.s : 0
        clip: true
        property int maxRows: Math.max(1, Math.floor(height / card.rowH))
        property var list: {
            var ev = card.events;
            if (!card.dropPastWhenFull || ev.length <= maxRows) return ev;
            var out = [];
            for (var i = 0; i < ev.length; i++) if (!ev[i].past) out.push(ev[i]);
            return out;
        }
        property int overflow: list.length > maxRows ? list.length - (maxRows - 1) : 0

        EmptyState {
            s: card.s
            visible: todayArea.list.length === 0
            emoji: card.unreachable ? "⚠️" : (card.configured ? "🌤️" : "📅")
            headline: card.unreachable ? "Can't reach your calendar"
                      : (card.configured ? (card.loaded ? (card.events.length ? "Nothing else today" : "Nothing scheduled today") : "Loading calendar…") : "No calendars yet")
            detail: card.unreachable ? card.errorText
                    : (card.configured ? (card.loaded ? "Enjoy the free time!" : "") : "Add your Google Calendar on the phone setup page")
        }
        Column {
            width: parent.width
            Repeater {
                model: todayArea.overflow > 0 ? todayArea.list.slice(0, todayArea.maxRows - 1) : todayArea.list
                Item {
                    width: parent.width
                    height: card.rowH
                    opacity: modelData.past ? 0.45 : 1
                    Rectangle {
                        id: bar
                        width: 9 * card.s
                        height: parent.height - 18 * card.s
                        anchors.verticalCenter: parent.verticalCenter
                        radius: width / 2
                        color: modelData.color
                    }
                    Text {
                        id: timeText
                        anchors.left: bar.right
                        anchors.leftMargin: 16 * card.s
                        anchors.verticalCenter: parent.verticalCenter
                        width: 150 * card.s
                        text: modelData.time
                        elide: Text.ElideRight
                        font.pixelSize: (modelData.time.length > 9 ? 22 : 26) * card.s
                        font.weight: Font.DemiBold
                        color: "#6A5D8E"
                    }
                    Text {
                        anchors.left: timeText.right
                        anchors.leftMargin: 10 * card.s
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        text: modelData.title
                        elide: Text.ElideRight
                        font.pixelSize: 32 * card.s
                        font.weight: Font.Medium
                        color: "#2E2A36"
                    }
                }
            }
            Text {
                visible: todayArea.overflow > 0
                height: card.rowH
                verticalAlignment: Text.AlignVCenter
                leftPadding: 25 * card.s
                text: "+ " + todayArea.overflow + " more today"
                font.pixelSize: 26 * card.s
                color: "#6A5D8E"
            }
        }
    }

    // ---- next few days (bottom) ----
    Rectangle {
        id: divider
        visible: card.showUpcoming
        anchors.bottom: upcomingCol.top
        anchors.bottomMargin: 16 * card.s
        width: parent.width
        height: 2 * card.s
        color: "#D3C8F0"
    }
    Column {
        id: upcomingCol
        visible: card.showUpcoming
        anchors.bottom: parent.bottom
        width: parent.width
        spacing: 12 * card.s
        Text {
            text: "Coming up"
            font.pixelSize: 28 * card.s
            font.weight: Font.Bold
            color: "#2E2A36"
        }
        Repeater {
            model: card.upcoming.slice(0, 3)
            Column {
                width: upcomingCol.width
                spacing: 2 * card.s
                Text {
                    text: modelData.label + "  ·  " + modelData.date
                    font.pixelSize: 24 * card.s
                    font.weight: Font.Bold
                    color: "#6A5D8E"
                }
                Text {
                    visible: modelData.events.length === 0
                    text: "Nothing planned"
                    font.pixelSize: 24 * card.s
                    color: "#8C86A0"
                }
                Repeater {
                    model: modelData.events.slice(0, modelData.events.length > 3 ? 2 : 3)
                    Row {
                        spacing: 10 * card.s
                        height: 36 * card.s
                        Rectangle {
                            width: 12 * card.s; height: width; radius: width / 2
                            anchors.verticalCenter: parent.verticalCenter
                            color: modelData.color
                        }
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            width: upcomingCol.width - 22 * card.s
                            elide: Text.ElideRight
                            text: (modelData.all_day ? "" : modelData.time + "  ") + modelData.title
                            font.pixelSize: 25 * card.s
                            color: "#2E2A36"
                        }
                    }
                }
                Text {
                    visible: modelData.events.length > 3
                    leftPadding: 22 * card.s
                    text: "+ " + (modelData.events.length - 2) + " more"
                    font.pixelSize: 22 * card.s
                    color: "#6A5D8E"
                }
            }
        }
    }
}
