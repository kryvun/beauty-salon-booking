workspace "Beauty salon booking" "Appointment requests for one salon" {
    model {
        client = person "Client" "Requests a visit and checks its status."
        admin = person "Administrator" "Chooses which requests to confirm."
        salon = softwareSystem "Beauty salon booking" "Manages appointment requests and the salon schedule." {
            web = container "Web App" "Shows available times, requests and decisions." "HTML, JavaScript" "Browser"
            api = container "API" "Checks times and applies appointment rules." "Python"
            db = container "Database" "Stores shifts, appointments and outgoing messages." "SQLite" "Database"
        }
        mail = softwareSystem "Email Service" "Delivers messages to clients." "External"
        client -> web "Requests or cancels a visit via"
        admin -> web "Reviews requests and records visits via"
        web -> api "Submits requests and reads results from" "JSON/HTTP"
        api -> db "Reads the schedule and saves decisions in" "SQL"
        api -> mail "Sends receipts and decisions via" "SMTP"
    }
    views {
        systemContext salon "context" {
            include *
            autolayout tb
        }
        container salon "containers" {
            include *
            autolayout tb
        }
        styles {
            element "Person" {
                shape Person
                background #51364f
                color #ffffff
            }
            element "Software System" {
                background #8b435a
                color #ffffff
            }
            element "Container" {
                background #88435b
                color #ffffff
            }
            element "Database" {
                shape Cylinder
                background #196360
                color #ffffff
            }
            element "Browser" {
                shape WebBrowser
            }
            element "External" {
                background #505b6c
                color #ffffff
            }
        }
    }
}
