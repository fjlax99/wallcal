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
    // Designed for a wide 1920x1080 screen. If the monitor is turned tall (rotation setting),
    // the same cards stack in a 1080x1920 portrait arrangement.
    property bool landscape: width > height
    property real s: landscape ? Math.min(width / 1920, height / 1080)
                               : Math.min(width / 1080, height / 1920)
    property real m: 28 * s
    property real gap: 20 * s
    // Text and row scale inside the cards. Below 1 = smaller type, more items per card.
    property real cs: s * 0.8

    property var wx: JSON.parse(backend.weatherJson)
    property var wk: JSON.parse(backend.workJson)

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

        // ---------------- sizes, in pixels on a 1920x1080 screen ----------------
        readonly property real headerH: (root.landscape ? 150 : 160) * root.s
        readonly property real clockW: 540 * root.s
        readonly property real weatherW: 420 * root.s
        readonly property real bidsW: 700 * root.s       // left column
        readonly property real middleW: 480 * root.s     // To Do; Bid coverage gets the rest
        // portrait (1080x1920)
        readonly property real pTodayH: 150 * root.s
        readonly property real pBidsH: 820 * root.s
        readonly property real pLeftW: (innerW - root.gap) * 0.52

        // ---- clock & date ----
        Item {
            id: clockArea
            x: root.m
            y: root.m
            width: root.landscape ? page.clockW : page.innerW - page.weatherW - root.gap
            height: page.headerH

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
            color: "#E6EBEE"
            x: root.m + page.innerW - width
            y: root.m
            width: page.weatherW
            height: page.headerH
        }

        // ---- today's meetings: a short strip between the clock and the weather ----
        // (landscape), or under the clock (portrait). Feed freshness is shown on the Bids card.
        TodayCard {
            id: today
            s: root.cs
            compact: true
            events: root.wk.today || []
            configured: true
            loaded: !!root.wk.loaded || !!root.wk.cal_loaded
            errorText: ""
            dropPastWhenFull: true
            rowH: 34 * root.s
            color: "#ECEAEF"
            x: root.landscape ? clockArea.x + clockArea.width + root.gap : root.m
            y: root.landscape ? root.m : clockArea.y + clockArea.height + root.gap
            width: root.landscape ? weather.x - root.gap - x : page.innerW
            height: root.landscape ? page.headerH : page.pTodayH
        }

        // ---- cards ----
        // landscape: Bids (left) | To Do | Bid coverage
        // portrait:  Bids on top, then To Do / Bid coverage side by side
        readonly property real bodyY: today.y + today.height + root.gap
        readonly property real bodyBottom: height - root.m

        BidsCard {
            id: bids
            s: root.s * 0.75     // a bit smaller than the other cards so 6 bids fit
            bids: root.wk.bids || []
            info: root.wk
            x: root.m
            y: page.bodyY
            width: root.landscape ? page.bidsW : page.innerW
            height: root.landscape ? page.bodyBottom - y : page.pBidsH
        }
        TasksCard {
            id: tasks
            s: root.cs
            groups: root.wk.tasks || []
            info: root.wk
            x: root.landscape ? bids.x + bids.width + root.gap : root.m
            y: root.landscape ? page.bodyY : bids.y + bids.height + root.gap
            width: root.landscape ? page.middleW : page.pLeftW
            height: page.bodyBottom - y
        }
        CoverageCard {
            id: coverage
            s: root.cs
            items: root.wk.coverage || []
            x: tasks.x + tasks.width + root.gap
            y: tasks.y
            width: root.m + page.innerW - x
            height: page.bodyBottom - y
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
