import QtQuick

// Work mode: To Do tasks grouped by list; flagged emails are their own group.
// Overdue = red, high importance = ★.
Card {
    id: card
    property var groups: []
    property var info: ({})
    property real headH: 50 * s
    property real rowH: 52 * s
    title: "To Do"
    color: "#F2EEE1"

    // Flatten groups into header/item rows so we can cut cleanly at the bottom.
    readonly property var rows: {
        var out = [];
        for (var i = 0; i < groups.length; i++) {
            var g = groups[i];
            out.push({head: true, name: g.name, count: g.items.length, overdue: g.overdue});
            for (var j = 0; j < g.items.length; j++) out.push(g.items[j]);
        }
        return out;
    }
    readonly property int taskCount: {
        var n = 0;
        for (var i = 0; i < groups.length; i++) n += groups[i].items.length;
        return n;
    }
    readonly property var shown: {
        var room = body.height, used = 0, out = [];
        for (var i = 0; i < rows.length; i++) {
            var h = rows[i].head ? headH : rowH;
            if (used + h > room - rowH) {    // keep room for the "+N more" line
                if (i === rows.length - 1 && used + h <= room) { out.push(rows[i]); }
                break;
            }
            out.push(rows[i]);
            used += h;
        }
        // drop a dangling group header at the end
        if (out.length && out[out.length - 1].head && out.length < rows.length) out.pop();
        return out;
    }
    readonly property int hidden: {
        var n = 0;
        for (var i = 0; i < shown.length; i++) if (!shown[i].head) n++;
        return taskCount - n;
    }

    EmptyState {
        s: card.s
        visible: card.taskCount === 0
        emoji: card.info.loaded ? "🎉" : ""
        headline: card.info.loaded ? "All caught up" : ""
        detail: ""
    }

    Column {
        width: parent.width
        Repeater {
            model: card.shown
            Item {
                width: parent.width
                height: modelData.head ? card.headH : card.rowH
                // group header
                Row {
                    visible: !!modelData.head
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: 6 * card.s
                    spacing: 12 * card.s
                    Text {
                        text: (modelData.name === "Flagged email" ? "✉  " : "") + (modelData.name || "")
                        font.pixelSize: 26 * card.s
                        font.weight: Font.Bold
                        color: "#6E6650"
                    }
                    Text {
                        anchors.baseline: parent.children[0].baseline
                        text: modelData.overdue ? modelData.overdue + " overdue" : ""
                        font.pixelSize: 21 * card.s
                        font.weight: Font.DemiBold
                        color: "#A34F4F"
                    }
                }
                // task row
                Item {
                    visible: !modelData.head
                    anchors.fill: parent
                    Rectangle {
                        id: box
                        width: 24 * card.s; height: width; radius: 6 * card.s
                        anchors.verticalCenter: parent.verticalCenter
                        color: "transparent"
                        border.width: 2.5 * card.s
                        border.color: modelData.overdue ? "#B86262" : "#BDB49A"
                    }
                    Text {
                        id: star
                        anchors.left: box.right
                        anchors.leftMargin: 10 * card.s
                        anchors.verticalCenter: parent.verticalCenter
                        width: 26 * card.s
                        text: modelData.star ? "★" : ""
                        font.pixelSize: 24 * card.s
                        color: "#B8955A"
                    }
                    Text {
                        id: due
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        text: modelData.due || ""
                        font.pixelSize: 22 * card.s
                        font.weight: modelData.overdue ? Font.Bold : Font.Normal
                        color: modelData.overdue ? "#A34F4F" : "#7A7466"
                    }
                    Text {
                        anchors.left: star.right
                        anchors.right: due.left
                        anchors.rightMargin: 10 * card.s
                        anchors.verticalCenter: parent.verticalCenter
                        elide: Text.ElideRight
                        text: modelData.title || ""
                        font.pixelSize: 27 * card.s
                        color: modelData.overdue ? "#A34F4F" : "#2E2A36"
                    }
                }
            }
        }
        Text {
            visible: card.hidden > 0
            height: card.rowH
            verticalAlignment: Text.AlignVCenter
            text: "+ " + card.hidden + " more"
            font.pixelSize: 24 * card.s
            color: "#6E6650"
        }
    }
}
