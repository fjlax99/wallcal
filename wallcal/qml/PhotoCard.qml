import QtQuick

// Family photo slideshow with smooth crossfades.
Rectangle {
    id: card
    property real s: 1
    property color pageColor: "#FBF7F2"
    property int count: backend.photoCount
    property int seconds: backend.photoSeconds
    property bool paused: backend.nightMode
    property Image front: null
    readonly property bool small: height < 480 * s   // landscape photo window
    property int failures: 0
    radius: 34 * s
    color: "#FBE1EA"

    function advance() {
        var url = backend.nextPhoto();
        if (!url)
            return;
        var back = (front === imgA) ? imgB : imgA;
        if (back.source.toString() === url && back.status === Image.Ready) {
            fadeTo(back);
            return;
        }
        back.waiting = true;
        back.source = url;
    }
    function fadeTo(img) {
        var old = front;
        front = img;
        img.opacity = 0;
        img.z = 2;
        if (old) old.z = 1;
        fade.target = img;
        fade.oldImage = old;
        fade.restart();
    }

    onCountChanged: {
        if (count > 0 && !front) advance();
        if (count === 0) { imgA.source = ""; imgB.source = ""; front = null; }
    }
    Component.onCompleted: if (count > 0) advance()

    Timer {
        interval: Math.max(5, card.seconds) * 1000
        running: card.count > 0 && !card.paused
        repeat: true
        onTriggered: card.advance()
    }

    component Photo: Image {
        property bool waiting: false
        anchors.fill: parent
        fillMode: Image.PreserveAspectCrop
        autoTransform: true
        asynchronous: true
        cache: false
        smooth: true
        mipmap: true
        opacity: 0
        visible: opacity > 0
        onStatusChanged: {
            if (!waiting) return;
            if (status === Image.Ready) { waiting = false; card.failures = 0; card.fadeTo(this); }
            else if (status === Image.Error) {
                waiting = false;
                if (++card.failures < 5) card.advance();
            }
        }
    }
    Photo { id: imgA }
    Photo { id: imgB }

    OpacityAnimator {
        id: fade
        property Item oldImage: null
        from: 0; to: 1
        duration: 1600
        easing.type: Easing.InOutQuad
        onFinished: if (oldImage && oldImage !== card.front) oldImage.opacity = 0
    }

    // Rounded corners for the photo: a band in the page colour that hides the
    // square corners (cheaper than a shader mask on the Pi's GPU).
    Rectangle {
        z: 5
        property real band: Math.ceil(card.radius * 0.45)
        anchors.fill: parent
        anchors.margins: -band
        radius: card.radius + band
        color: "transparent"
        border.width: band
        border.color: card.pageColor
        visible: card.count > 0
    }

    // Placeholder until photos are added
    Column {
        anchors.centerIn: parent
        width: parent.width - 60 * card.s
        spacing: (card.small ? 8 : 14) * card.s
        visible: card.count === 0
        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: "📷"
            visible: !card.small
            font.pixelSize: 80 * card.s
        }
        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            text: "📷  Add family photos"
            font.pixelSize: (card.small ? 32 : 36) * card.s
            font.weight: Font.Bold
            color: "#2E2A36"
        }
        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            text: backend.setupUrl ? (card.small ? "Scan, or open " : "Scan with your phone, or open\n") + backend.setupUrl
                                   : "Connect the Pi to Wi-Fi to add photos"
            font.pixelSize: 23 * card.s
            color: "#8A4B63"
        }
        Image {
            anchors.horizontalCenter: parent.horizontalCenter
            width: (card.small ? 170 : 190) * card.s
            height: width
            visible: backend.qrSource !== ""
            source: backend.qrSource
            cache: false
            smooth: false
        }
    }
}
