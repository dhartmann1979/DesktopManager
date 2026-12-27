import QtQuick
import QtQuick.Layouts
import "../components"

PageArea {
    id: page
    title: "Updates"
    readonly property var info: JSON.parse(updates.json)
    readonly property var own: info.app

    Glass {
        id: self
        readonly property bool news: !!page.own.ready || !!page.own.new
        Layout.fillWidth: true
        implicitHeight: appBody.implicitHeight + 44
        border.color: news ? Theme.tint(Theme.accent, 0.6) : Theme.line
        LightStage { anchors.fill: parent; focusX: 70; reach: 190; beamed: false; based: false; lit: self.news || !page.own.state }
        ColumnLayout {
            id: appBody
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 22 }
            spacing: 18
            RowLayout {
                Layout.fillWidth: true
                spacing: 20
                Image { source: Theme.brand + "desktopmanager.svg"; sourceSize: Qt.size(192, 192); Layout.preferredWidth: 96; Layout.preferredHeight: 96 }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Txt { text: "DesktopManager"; color: Theme.dim }
                    Row {
                        spacing: 12
                        Txt { id: version; text: page.own.version; font.family: Theme.mono; font.pixelSize: 32; font.weight: 700 }
                        Icon { visible: self.news; anchors.verticalCenter: version.verticalCenter; name: "right"; size: 22; color: Theme.accent }
                        Txt { visible: self.news; text: page.own.ready || page.own.new; font.family: Theme.mono; font.pixelSize: 32; font.weight: 700; color: Theme.accent }
                    }
                    Txt {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        color: Theme.dim
                        font.pixelSize: 13
                        text: page.own.state === "checking" ? "Suche nach einer neuen Version …"
                        : page.own.state === "loading" ? "Version " + page.own.new + " wird geladen und geprüft …"
                        : page.own.ready ? "Version " + page.own.ready + " ist bereit. Sie gilt nach einem Neustart der App."
                        : page.own.new && page.own.kind === "source" ? "Version " + page.own.new + " ist da. Die App läuft aus dem Quellordner: Hol sie dort mit git pull und starte neu."
                        : page.own.new && page.own.kind === "system" ? "Version " + page.own.new + " ist da. Sie kommt über die Paketverwaltung deines Systems."
                        : page.own.new ? "Version " + page.own.new + " ist da."
                        : page.own.checked ? "Du hast die neueste Version." : "Neue Versionen kommen von GitHub."
                    }
                }
                Pill { visible: !!page.own.ready; primary: true; icon: "refresh"; text: "Jetzt neu starten"; enabled: !page.info.firmware.flashing; onClicked: updates.restart() }
                Pill { visible: !page.own.ready && !!page.own.new && page.own.kind === "installed"; primary: true; icon: "download"; text: "Laden"; enabled: !page.own.state; onClicked: updates.loadApp() }
                Pill { visible: !page.own.ready; icon: "refresh"; text: "Suchen"; enabled: !page.own.state; onClicked: updates.checkApp() }
            }
            Txt { visible: !!page.own.notes; Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.MarkdownText; color: Theme.dim; font.pixelSize: 13; text: page.own.notes }
            Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.line }
            RowLayout {
                Layout.fillWidth: true
                Txt { Layout.fillWidth: true; text: "Neue Versionen"; font.weight: 600 }
                Segments {
                    options: [{ label: "Selbst einspielen", value: "auto" }, { label: "Nur melden", value: "notify" }, { label: "Aus", value: "off" }]
                    value: Theme.settings.updates
                    onPicked: value => backend.setApp("updates", JSON.stringify(value))
                }
            }
        }
    }
    RescueCard { visible: !!info.show && !!info.waiting || !!info.busy }   // nur was hängt und zurückgeholt werden muss
    Card {
        icon: "lock"
        title: "Service-Menü"
        hint: "Firmware von Geräten und Empfängern schreiben. Nur für Notfälle und auf eigenes Risiko: Ein Gerät kann danach dauerhaft unbrauchbar sein."
        extra: Pill { danger: true; text: "Zum Service-Menü"; onClicked: app.open("Service", "") }
    }
}
