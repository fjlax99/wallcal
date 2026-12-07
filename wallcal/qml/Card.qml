import QtQuick

// Rounded pastel card with an optional title and a small "last updated" note.
Rectangle {
    id: card
    property real s: 1
    property string title: ""
    property string note: ""
    property bool noteWarn: false
    property real padding: 30 * s
    default property alias content: body.data
    readonly property alias body: body

    radius: 34 * s
    color: "#DCEBFB"

    Text {
        id: titleText
        x: card.padding
        y: 22 * card.s
        visible: card.title !== ""
        text: card.title
        font.pixelSize: 36 * card.s
        font.weight: Font.Bold
        color: "#2E2A36"
    }
    Text {
        id: noteText
        anchors.right: parent.right
        anchors.rightMargin: card.padding
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 14 * card.s
        visible: card.note !== ""
        text: card.note
        font.pixelSize: 18 * card.s
        color: card.noteWarn ? "#B5475C" : "#857E92"
    }
    Item {
        id: body
        clip: true
        anchors.fill: parent
        anchors.topMargin: card.title !== "" ? 82 * card.s : card.padding * 0.8
        anchors.leftMargin: card.padding
        anchors.rightMargin: card.padding
        anchors.bottomMargin: card.note !== "" ? 42 * card.s : card.padding * 0.8
    }
}
