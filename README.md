 Docker Setup
Start the project by running the docker 
Check the container is running and 
In the left corner below engine running should be visible


Start the project in Vs code Run
      docker-compose down        (to clear the old network cache)
      docker-compose up --build  (to spin up the corrected architecture)

Set up ngrok tunneling for Tenant management

go to ngrok
go to your authtoken
copy the below(show auth token)
paste the above in vs code terminal
''powershell''
ngrok config add-authtoken 3DXiBhAyyLtYMxcHD0zyyEUwZ2I_VJKjQ52vcYxRgU1bKAb9
 
next run the below command to start the tunnel
''powershell''
    ngrok http 8000
