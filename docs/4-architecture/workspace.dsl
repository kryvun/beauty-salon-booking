workspace "Beauty salon booking" "System description" {
    model {
        roleOne = person "Role One" "Goal of the first person"
        roleTwo = person "Role Two" "Goal of the second person"

        systemA = softwareSystem "Beauty salon booking" "System responsibility" {
            client = container "Client" "Client responsibility" "Client technology" "Browser"
            service = container "Service" "Service responsibility" "Service technology"
            dataStore = container "Data Store" "Data to remember" "Storage technology" "Database"
        }

        externalService = softwareSystem "External System" "External responsibility" "External"

        roleOne -> client "First goal"
        roleTwo -> client "Second goal"
        client -> service "Operation" "Protocol"
        service -> dataStore "Data operation" "Query language"
        service -> externalService "External operation" "Protocol"
    }

    views {
        systemContext systemA "context" {
            include *
            autolayout tb
        }
        container systemA "containers" {
            include *
            autolayout tb
        }
        styles {
            element "Person" {
                shape Person
                background #08427b
                color #ffffff
            }
            element "Software System" {
                background #1168bd
                color #ffffff
            }
            element "External" {
                background #8a8a8a
                color #ffffff
            }
            element "Container" {
                background #438dd5
                color #ffffff
            }
            element "Database" {
                shape Cylinder
            }
            element "Browser" {
                shape WebBrowser
            }
        }
    }
}
