import QtQuick

// Big friendly message for empty cards.
Column {
    property real s: 1
    property string emoji: ""
    property string headline: ""
    property string detail: ""
    anchors.centerIn: parent
    width: parent.width
    spacing: 12 * s
    Text {
        width: parent.width
        horizontalAlignment: Text.AlignHCenter
        text: parent.emoji
        visible: text !== ""
        font.pixelSize: 72 * parent.s
    }
    Text {
        width: parent.width
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        text: parent.headline
        font.pixelSize: 36 * parent.s
        font.weight: Font.DemiBold
        color: "#2E2A36"
    }
    Text {
        width: parent.width
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        text: parent.detail
        visible: text !== ""
        font.pixelSize: 24 * parent.s
        color: "#6E6880"
    }
}
