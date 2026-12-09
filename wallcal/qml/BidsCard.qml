import QtQuick

// bids due, soonest first, with a live countdown.
// Red = due within 48 hours, amber = within 7 days.
Card {
    id: card
    property var bids: []
    property var info: ({})          // work view: configured / loaded / error
    property real rowH: 150 * s
    property real rowGap: 14 * s
    property real moreH: 44 * s
    title: "Bids due"
    color: "#F1EAE5"

    readonly property int fitAll: Math.max(1, Math.floor((body.height + rowGap) / (rowH + rowGap)))
    readonly property int fitWithMore: Math.max(1, Math.floor((body.height - moreH + rowGap) / (rowH + rowGap)))
    readonly property int showCount: bids.length <= fitAll ? bids.length : fitWithMore
    readonly property int overflow: bids.length - showCount

    function barColor(u) { return u === "red" ? "#B86262" : (u === "amber" ? "#C49A55" : "#A9B4C4") }
    function countColor(u) { return u === "red" ? "#A34F4F" : (u === "amber" ? "#94703A" : "#3A3642") }

    Text {
        parent: card
        anchors.right: parent.right
        anchors.rightMargin: card.padding
        y: 32 * card.s
        // Open-bid count plus feed freshness; a stale or broken feed shows here in red.
        readonly property bool warn: !!card.info.feed_note || !!card.info.stale
        visible: text !== ""
        text: warn ? (card.info.feed_note || card.info.updated || "")
                   : [card.bids.length ? card.bids.length + (card.bids.length === 1 ? " open bid" : " open bids") : "",
                      card.info.updated || ""].filter(function(x) { return x !== ""; }).join("  ·  ")
        font.pixelSize: 24 * card.s
        font.weight: warn ? Font.Bold : Font.Normal
        color: warn ? "#A34F4F" : "#857A72"
    }

    EmptyState {
        s: card.s
        visible: card.bids.length === 0
        emoji: !card.info.configured ? "🔑" : (card.info.error && !card.info.loaded ? "⚠️" : (card.info.loaded ? "✅" : "⏳"))
        headline: !card.info.configured ? "Work feed not set up"
                  : (card.info.error && !card.info.loaded ? "Can't reach the work feed"
                  : (card.info.loaded ? "No bids due" : "Loading work feed…"))
        detail: !card.info.configured ? "Add the feed repo on the phone setup page (Work feed)"
                : (card.info.error && !card.info.loaded ? card.info.error : "")
    }

    Column {
        width: parent.width
        spacing: card.rowGap
        Repeater {
            model: card.bids.slice(0, card.showCount)
            Rectangle {
                width: parent.width
                height: card.rowH
                radius: 22 * card.s
                color: "#FBF9F7"
                Rectangle {
                    id: bar
                    x: 14 * card.s
                    width: 10 * card.s
                    height: parent.height - 28 * card.s
                    anchors.verticalCenter: parent.verticalCenter
                    radius: width / 2
                    color: card.barColor(modelData.urgency)
                }
                Text {
                    id: projectText
                    anchors.left: bar.right
                    anchors.leftMargin: 18 * card.s
                    anchors.right: parent.right
                    anchors.rightMargin: 22 * card.s
                    y: 14 * card.s
                    text: modelData.project
                    elide: Text.ElideRight
                    font.pixelSize: 34 * card.s
                    font.weight: Font.DemiBold
                    color: "#2E2A36"
                }
                Text {
                    id: details
                    anchors.left: bar.right
                    anchors.leftMargin: 18 * card.s
                    anchors.right: parent.right
                    anchors.rightMargin: 22 * card.s
                    anchors.top: projectText.bottom
                    anchors.topMargin: 6 * card.s
                    elide: Text.ElideRight
                    text: {
                        var bits = [];
                        if (modelData.gc) bits.push(modelData.gc);
                        if (modelData.location) bits.push(modelData.location);
                        if (modelData.addenda !== null && modelData.addenda !== undefined)
                            bits.push(modelData.addenda + (modelData.addenda === 1 ? " addendum" : " addenda"));
                        return bits.join("  ·  ");
                    }
                    font.pixelSize: 25 * card.s
                    color: "#5C566B"
                }
                Text {
                    anchors.left: details.left
                    anchors.right: countdown.left
                    anchors.rightMargin: 16 * card.s
                    anchors.top: details.bottom
                    anchors.topMargin: 6 * card.s
                    elide: Text.ElideRight
                    text: "Due " + modelData.due + (modelData.status ? "  ·  " + modelData.status : "")
                    font.pixelSize: 24 * card.s
                    color: "#857E92"
                }
                Text {
                    id: countdown
                    anchors.right: parent.right
                    anchors.rightMargin: 22 * card.s
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: 8 * card.s
                    text: modelData.countdown
                    font.pixelSize: 38 * card.s
                    font.weight: Font.Bold
                    color: card.countColor(modelData.urgency)
                }
            }
        }
        Text {
            visible: card.overflow > 0
            height: card.moreH
            verticalAlignment: Text.AlignVCenter
            leftPadding: 24 * card.s
            text: "+ " + card.overflow + (card.overflow === 1 ? " more bid" : " more bids")
            font.pixelSize: 26 * card.s
            color: "#857A72"
        }
    }
}
