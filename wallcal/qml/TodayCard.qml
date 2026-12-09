import QtQuick

Card {
    id: card
    property var events: []
    property bool configured: true
    property bool loaded: true
    property string errorText: ""
    readonly property bool unreachable: configured && !loaded && errorText !== ""
    property real rowH: 70 * s
    property bool dropPastWhenFull: false  // hide finished meetings if space is short
    property bool compact: false           // short strip: "Today" label on the left, no card title
    title: compact ? "" : "Today"
    color: "#E8E1FA"

    Text {
        id: sideLabel
        visible: card.compact
        anchors.verticalCenter: parent.verticalCenter
        width: visible ? 130 * card.s : 0
        text: "Today"
        font.pixelSize: 36 * card.s
        font.weight: Font.Bold
        color: "#2E2A36"
    }

    // ---- today's meetings and calendar events ----
    Item {
        id: todayArea
        anchors.top: parent.top
        anchors.left: sideLabel.right
        anchors.right: parent.right
        anchors.bottom: parent.bottom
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
            emoji: card.compact ? "" : card.unreachable ? "⚠️" : (card.configured ? "🌤️" : "📅")
            headline: card.unreachable ? "Can't reach your calendar"
                      : (card.configured ? (card.loaded ? (card.events.length ? "Nothing else today" : "Nothing scheduled today") : "Loading calendar…") : "No calendars yet")
            detail: card.unreachable ? card.errorText
                    : (card.configured ? (card.loaded ? "" : "") : "Add the work feed on the phone setup page")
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
}
