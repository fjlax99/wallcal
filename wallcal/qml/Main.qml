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
    // Two layouts: portrait (designed at 1080x1920) and landscape (1920x1080).
    // Which one is used follows the screen shape, i.e. the rotation setting.
    property bool landscape: width > height
    property real s: landscape ? Math.min(width / 1920, height / 1080)
                               : Math.min(width / 1080, height / 1920)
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
        readonly property real innerH: height - 2 * root.m

        // ---------------- portrait sizes (1080x1920) ----------------
        readonly property real pHeaderH: 160 * root.s
        readonly property real pCountH: 100 * root.s
        readonly property real pRow1H: 590 * root.s          // month + photos
        readonly property real pLeftW: (innerW - root.gap) * 0.56

        // ---------------- landscape sizes (1920x1080) ----------------
        readonly property real lHeaderH: 150 * root.s
        readonly property real lClockW: 540 * root.s
        readonly property real lWeatherW: 420 * root.s
        readonly property real lTodayW: 520 * root.s
        readonly property real lTodayH: 440 * root.s         // Today on top, photos below
        readonly property real lMiddleW: 760 * root.s        // month over shopping list
        readonly property real lMonthH: 460 * root.s
        readonly property real lBodyY: root.m + lHeaderH + root.gap
        readonly property real lBodyH: height - lBodyY - root.m

        // ---- clock & date ----
        Item {
            id: clockArea
            x: root.m
            y: root.m
            width: root.landscape ? page.lClockW : page.innerW - page.lWeatherW - root.gap
            height: root.landscape ? page.lHeaderH : page.pHeaderH

            Row {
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
                width: parent.width
                elide: Text.ElideRight
                text: backend.dateText
                font.pixelSize: 40 * root.s
                font.weight: Font.Medium
                color: "#5C566B"
            }
        }

        WeatherCard {
            id: weather
            s: root.s
            w: root.wx
            x: root.m + page.innerW - width
            y: root.m
            width: page.lWeatherW
            height: root.landscape ? page.lHeaderH : page.pHeaderH
        }

        CountdownCard {
            id: countdowns
            s: root.s
            items: root.cal.countdowns || []
            x: root.landscape ? clockArea.x + clockArea.width + root.gap : root.m
            y: root.landscape ? root.m : clockArea.y + clockArea.height + root.gap
            width: root.landscape ? weather.x - root.gap - x : page.innerW
            height: root.landscape ? page.lHeaderH : page.pCountH
        }

        TodayCard {
            id: today
            s: root.s
            events: root.cal.today || []
            upcoming: root.cal.upcoming || []
            configured: !!root.cal.configured
            loaded: !!root.cal.loaded
            errorText: root.cal.error || ""
            showUpcoming: !root.landscape
            x: root.m
            y: root.landscape ? page.lBodyY : month.y + month.height + root.gap
            width: root.landscape ? page.lTodayW : page.pLeftW
            height: root.landscape ? page.lTodayH : root.height - y - root.m
        }

        MonthCard {
            id: month
            s: root.s
            month: root.cal.month || ({})
            note: root.cal.updated || ""
            noteWarn: !!root.cal.stale
            x: root.landscape ? page.lTodayW + root.m + root.gap : root.m
            y: root.landscape ? page.lBodyY : countdowns.y + countdowns.height + root.gap
            width: root.landscape ? page.lMiddleW : page.pLeftW
            height: root.landscape ? page.lMonthH : page.pRow1H
        }

        PhotoCard {
            id: photos
            s: root.s
            pageColor: root.pageColor
            // landscape: under Today (left); portrait: beside the month
            x: root.landscape ? root.m : month.x + month.width + root.gap
            y: root.landscape ? today.y + today.height + root.gap : month.y
            width: root.landscape ? page.lTodayW : root.m + page.innerW - x
            height: root.landscape ? page.lBodyY + page.lBodyH - y : month.height
        }

        ShoppingCard {
            id: shopping
            s: root.s
            info: root.shop
            // landscape: under the month; portrait: beside Today
            x: root.landscape ? month.x : today.x + today.width + root.gap
            y: root.landscape ? month.y + month.height + root.gap : today.y
            width: root.landscape ? month.width : root.m + page.innerW - x
            height: root.landscape ? page.lBodyY + page.lBodyH - y : today.height
        }

        UpcomingCard {
            id: upcoming
            s: root.s
            visible: root.landscape
            days: root.cal.upcoming || []
            x: month.x + month.width + root.gap
            y: page.lBodyY
            width: root.m + page.innerW - x
            height: page.lBodyH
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
