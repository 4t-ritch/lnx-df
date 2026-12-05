// Plain, early-web style login: one bordered window, no blur, no rounding.
import QtQuick 2.15
import QtQuick.Window 2.15

Rectangle {
    id: root
    color: "#1a1b1c"

    readonly property color ink: "#1a1b1c"
    readonly property color panel: "#272728"
    readonly property color raised: "#343435"
    readonly property color paper: "#dedee0"
    readonly property color secondary: "#c1c1c3"
    readonly property color muted: "#a9aaad"
    readonly property string face: "Noto Sans"
    // Overall size factor; borders stay 1px for a crisp, flat look.
    readonly property real u: Math.max(1.6, Math.min(width / 1920, height / 1080) * 1.8)
    property int sessionIndex: sessionModel.lastIndex >= 0 ? sessionModel.lastIndex : 0

    // SDDM opens one greeter per screen and Xsetup hands X keyboard focus to
    // the Xiaomi one. Focus requested before the window is active is lost, so
    // poll until this window is active and its password field owns focus.
    Timer {
        interval: 250; running: true; repeat: true
        property int tries: 0
        onTriggered: {
            if (root.Window.window && root.Window.window.active) {
                passwordField.takeFocus()
                if (passwordField.typing)
                    running = false
            }
            if (++tries >= 240)
                running = false
        }
    }

    function doLogin() {
        message.text = ""
        sddm.login(userField.text, passwordField.text, sessionIndex)
    }

    Connections {
        target: sddm
        function onLoginFailed() {
            message.text = "Login failed."
            passwordField.text = ""
            passwordField.takeFocus()
        }
    }

    Image {
        anchors.fill: parent
        source: config.background
        fillMode: Image.PreserveAspectCrop
        opacity: 0.45
    }

    // Window
    Rectangle {
        id: box
        width: 360 * root.u
        height: column.implicitHeight + titleBar.height + 2
        anchors.centerIn: parent
        color: root.panel
        border.color: root.muted
        border.width: 1

        Rectangle {
            id: titleBar
            x: 1; y: 1
            width: parent.width - 2
            height: 24 * root.u
            color: root.raised
            Text {
                anchors.verticalCenter: parent.verticalCenter
                x: 8 * root.u
                text: "Log in"
                color: root.paper
                font.family: root.face
                font.pixelSize: 13 * root.u
                font.bold: true
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                anchors.right: parent.right
                anchors.rightMargin: 8 * root.u
                text: Qt.formatDateTime(clock.now, "ddd d MMM yyyy  HH:mm")
                color: root.secondary
                font.family: root.face
                font.pixelSize: 12 * root.u
            }
        }
        Rectangle { x: 1; y: titleBar.height + 1; width: parent.width - 2; height: 1; color: root.muted }

        Column {
            id: column
            x: 16 * root.u
            y: titleBar.height + 2
            width: parent.width - 32 * root.u
            spacing: 8 * root.u
            topPadding: 14 * root.u
            bottomPadding: 14 * root.u

            Text { text: "User:"; color: root.secondary; font.family: root.face; font.pixelSize: 13 * root.u }
            Field {
                id: userField
                text: userModel.lastUser
                KeyNavigation.tab: passwordField
                onAccepted: passwordField.takeFocus()
            }
            Text { text: "Password:"; color: root.secondary; font.family: root.face; font.pixelSize: 13 * root.u }
            Field {
                id: passwordField
                echoMode: TextInput.Password
                focus: true
                KeyNavigation.tab: sessionButton
                onAccepted: root.doLogin()
            }

            Text {
                id: message
                text: keyboard.capsLock ? "Caps Lock is on." : ""
                color: root.paper
                font.family: root.face
                font.pixelSize: 12 * root.u
                height: 16 * root.u
            }

            Row {
                spacing: 6 * root.u
                Button98 {
                    id: sessionButton
                    width: 190 * root.u
                    label: "Session: " + (sessionModel.data(sessionModel.index(root.sessionIndex, 0), Qt.UserRole + 4) || "default")
                    onClicked: root.sessionIndex = (root.sessionIndex + 1) % Math.max(1, sessionModel.rowCount())
                }
                Button98 { width: column.width - 196 * root.u; label: "OK"; strong: true; onClicked: root.doLogin() }
            }

            Rectangle { width: column.width; height: 1; color: root.raised }

            Row {
                spacing: 6 * root.u
                Button98 { label: "Shut down"; visible: sddm.canPowerOff; onClicked: sddm.powerOff() }
                Button98 { label: "Restart"; visible: sddm.canReboot; onClicked: sddm.reboot() }
                Button98 { label: "Sleep"; visible: sddm.canSuspend; onClicked: sddm.suspend() }
            }
        }
    }

    QtObject {
        id: clock
        property date now: new Date()
    }
    Timer { interval: 1000; running: true; repeat: true; onTriggered: clock.now = new Date() }

    component Field: Rectangle {
        property alias text: input.text
        property alias echoMode: input.echoMode
        signal accepted()
        width: column.width
        height: 26 * root.u
        color: root.ink
        border.color: input.activeFocus ? root.paper : root.muted
        border.width: 1
        TextInput {
            id: input
            anchors.fill: parent
            anchors.margins: 5 * root.u
            verticalAlignment: TextInput.AlignVCenter
            color: root.paper
            selectionColor: root.raised
            font.family: root.face
            font.pixelSize: 13 * root.u
            clip: true
            passwordCharacter: "*"
            onAccepted: parent.accepted()
        }
        readonly property bool typing: input.activeFocus
        function takeFocus() { input.forceActiveFocus() }
        // KeyNavigation focuses the wrapper; hand focus to the text input.
        onFocusChanged: if (focus) input.forceActiveFocus()
    }

    component Button98: Rectangle {
        property string label
        property bool strong: false
        signal clicked()
        width: Math.max(72 * root.u, caption.implicitWidth + 20 * root.u)
        height: 26 * root.u
        color: mouse.pressed ? root.ink : (mouse.containsMouse || activeFocus ? root.raised : root.panel)
        border.color: activeFocus ? root.paper : root.muted
        border.width: 1
        Keys.onReturnPressed: clicked()
        Keys.onSpacePressed: clicked()
        Text {
            id: caption
            anchors.centerIn: parent
            width: parent.width - 10 * root.u
            horizontalAlignment: Text.AlignHCenter
            elide: Text.ElideRight
            text: parent.label
            color: root.paper
            font.family: root.face
            font.pixelSize: 13 * root.u
            font.bold: parent.strong
        }
        MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; onClicked: parent.clicked() }
    }
}
