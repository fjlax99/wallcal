import QtQuick
import QtQuick.Window

Window {
    id: root
    width: startWidth
    height: startHeight
    visible: true
    visibility: startFullScreen ? Window.FullScreen : Window.Windowed
    title: "WallCal"
    color: pageColor

    readonly property color pageColor: "#FBF7F2"
    readonly property color ink: "#2E2A36"
    // Designed for 1080x1920 portrait; scales to other sizes.
    property real s: Math.min(width / 1080, height / 1920)
    property real m: 28 * s
    property real gap: 20 * s

    property var cal: JSON.parse(backend.calendarJson)
    property var shop: JSON.parse(backend.shoppingJson)
    property var wx: JSON.parse(backend.weatherJson)

    function saveScreenshot(path) {
        contentItem.grabToImage(function(result) { result.saveToFile(path); Qt.quit(); });
    }

    Rectangle {
        anchors.fill: parent
        color: root.pageColor
    }

    Item {
        id: page
        width: root.width
        height: root.height
        // Anti burn-in: drift the whole layout a few pixels now and then.
        x: backend.shiftX * root.s
        y: backend.shiftY * root.s
        Behavior on x { NumberAnimation { duration: 3000; easing.type: Easing.InOutSine } }
        Behavior on y { NumberAnimation { duration: 3000; easing.type: Easing.InOutSine } }

        readonly property real innerW: width - 2 * root.m
        readonly property real leftW: (innerW - root.gap) * 0.56
        readonly property real rightW: innerW - root.gap - leftW

        // ---- clock, date, weather ----
        Item {
            id: header
            x: root.m
            y: root.m
            width: page.innerW
            height: 160 * root.s

            Row {
                id: clockRow
                y: -10 * root.s
                spacing: 10 * root.s
                Text {
                    id: clock
                    text: backend.clockText
                    font.pixelSize: 112 * root.s
                    font.weight: Font.Bold
                    color: root.ink
                }
                Text {
                    anchors.baseline: clock.baseline
                    text: backend.ampmText
                    font.pixelSize: 40 * root.s
                    font.weight: Font.DemiBold
                    color: "#857E92"
                }
            }
            Text {
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 2 * root.s
                anchors.right: weather.left
                anchors.rightMargin: root.gap
                anchors.left: parent.left
                elide: Text.ElideRight
                text: backend.dateText
                font.pixelSize: 40 * root.s
                font.weight: Font.Medium
                color: "#5C566B"
            }
            WeatherCard {
                id: weather
                s: root.s
                w: root.wx
                anchors.right: parent.right
                width: 420 * root.s
                height: parent.height
            }
        }

        CountdownCard {
            id: countdowns
            s: root.s
            items: root.cal.countdowns || []
            x: root.m
            y: header.y + header.height + root.gap
            width: page.innerW
            height: 100 * root.s
        }

        MonthCard {
            id: month
            s: root.s
            month: root.cal.month || ({})
            note: root.cal.updated || ""
            noteWarn: !!root.cal.stale
            x: root.m
            y: countdowns.y + countdowns.height + root.gap
            width: page.leftW
            height: 590 * root.s
        }
        PhotoCard {
            id: photos
            s: root.s
            pageColor: root.pageColor
            x: month.x + month.width + root.gap
            y: month.y
            width: page.rightW
            height: month.height
        }
        TodayCard {
            id: today
            s: root.s
            events: root.cal.today || []
            upcoming: root.cal.upcoming || []
            configured: !!root.cal.configured
            loaded: !!root.cal.loaded
            errorText: root.cal.error || ""
            x: root.m
            y: month.y + month.height + root.gap
            width: page.leftW
            height: root.height - y - root.m
        }
        ShoppingCard {
            id: shopping
            s: root.s
            info: root.shop
            x: today.x + today.width + root.gap
            y: today.y
            width: page.rightW
            height: today.height
        }
    }

    SetupOverlay {
        anchors.fill: parent
        s: root.s
        visible: backend.setupNeeded
    }

    // Night-mode fallback when the HDMI output can't be switched off.
    Rectangle {
        anchors.fill: parent
        color: "black"
        visible: backend.blackScreen
        z: 100
    }
}
