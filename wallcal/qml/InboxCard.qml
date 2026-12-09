import QtQuick

// Work mode: emails waiting for a reply, plus new addenda and quotes.
Card {
    id: card
    property var inbox: ({})
    property real headH: 40 * s
    property real rowH: 56 * s        // with a second line
    property real rowH1: 40 * s       // one line only
    function h(r) { return r.head ? headH : (r.sub ? rowH : rowH1) }
    title: "Replies & addenda"
    color: "#E6ECE8"

    readonly property var rows: {
        var out = [], r = inbox.replies || [], a = inbox.addenda || [], q = inbox.quotes || [];
        if (r.length) {
            out.push({head: "Replies needed", count: r.length});
            for (var i = 0; i < r.length; i++)
                out.push({main: r[i].from + (r[i].subject ? " – " + r[i].subject : ""),
                          sub: r[i].project, age: r[i].age, icon: "↩"});
        }
        if (a.length) {
            out.push({head: "New addenda", count: a.length});
            for (var j = 0; j < a.length; j++)
                out.push({main: a[j].project + (a[j].number ? " · Add. " + a[j].number : ""),
                          sub: a[j].summary, age: a[j].age, icon: "📄"});
        }
        if (q.length) {
            out.push({head: "New quotes", count: q.length});
            for (var k = 0; k < q.length; k++)
                out.push({main: (q[k].from || "Quote") + (q[k].trade ? " (" + q[k].trade + ")" : ""),
                          sub: q[k].project, age: q[k].age, icon: "💲"});
        }
        return out;
    }
    readonly property var shown: {
        var room = body.height, used = 0, out = [];
        for (var i = 0; i < rows.length; i++) {
            var h = card.h(rows[i]);
            if (used + h > room - (i < rows.length - 1 ? rowH1 : 0)) break;
            out.push(rows[i]);
            used += h;
        }
        if (out.length && out[out.length - 1].head && out.length < rows.length) out.pop();
        return out;
    }
    readonly property int hidden: {
        var n = 0;
        for (var i = shown.length; i < rows.length; i++) if (!rows[i].head) n++;
        return n;
    }

    EmptyState {
        s: card.s
        visible: card.rows.length === 0
        headline: "Inbox is quiet"
    }

    Column {
        width: parent.width
        Repeater {
            model: card.shown
            Item {
                width: parent.width
                height: card.h(modelData)
                Text {
                    visible: !!modelData.head
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: 6 * card.s
                    text: (modelData.head || "") + "  " + (modelData.count || "")
                    font.pixelSize: 24 * card.s
                    font.weight: Font.Bold
                    color: "#55695E"
                }
                Item {
                    visible: !modelData.head
                    anchors.fill: parent
                    Text {
                        id: icon
                        width: 34 * card.s
                        y: 6 * card.s
                        text: modelData.icon || ""
                        font.pixelSize: 22 * card.s
                        color: "#55695E"
                    }
                    Text {
                        id: age
                        anchors.right: parent.right
                        y: 8 * card.s
                        text: modelData.age || ""
                        font.pixelSize: 20 * card.s
                        color: "#7E8A83"
                    }
                    Text {
                        anchors.left: icon.right
                        anchors.right: age.left
                        anchors.rightMargin: 10 * card.s
                        y: 2 * card.s
                        elide: Text.ElideRight
                        text: modelData.main || ""
                        font.pixelSize: 26 * card.s
                        font.weight: Font.Medium
                        color: "#2E2A36"
                    }
                    Text {
                        anchors.left: icon.right
                        anchors.right: parent.right
                        y: 30 * card.s
                        visible: text !== ""
                        elide: Text.ElideRight
                        text: modelData.sub || ""
                        font.pixelSize: 21 * card.s
                        color: "#66706A"
                    }
                }
            }
        }
        Text {
            visible: card.hidden > 0
            height: card.rowH1
            verticalAlignment: Text.AlignVCenter
            text: "+ " + card.hidden + " more"
            font.pixelSize: 22 * card.s
            color: "#55695E"
        }
    }
}
